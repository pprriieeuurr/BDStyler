"""The recordable DVD of a burn: what its disc holds, and what writing it asks for.

The order of a burn stays that of :mod:`.engine`; this module says, for each kind of DVD, whether
the disc can be burned, what comes before the first sector and how it is closed (MMC-5; the
sequences were compared with what growisofs and libburn send, whose code is not used):

* DVD+R: written from its first sector, then its track and the disc are closed (finalized);
* DVD+R DL: the same, closed in the only way such a disc is;
* DVD+RW: written over; a new one is formatted first, in the background, while it is written,
  and closing the session stops the format;
* DVD-R: written in one go ("disc-at-once"): write parameters, calibration of the laser, then its
  track is reserved for the whole image; the drive closes the disc when its buffer is flushed;
* DVD-RW: as a DVD-R, blanked first (quickly) when it holds something or was formatted to be
  written over.

A DVD is written in whole error-correction blocks of 16 sectors: the image is padded to one. The
DVD-R DL and the DVD-RAM are not burned. No DVD burn was tried on a real drive: experimental.

No Qt import, nothing of the operating system here.
"""

from __future__ import annotations

from dataclasses import dataclass

from .job import Disc, DiscState
from .mmc import (
    FORMAT_DVD_PLUS_RW,
    FORMAT_DVD_RW_QUICK,
    FORMAT_FULL,
    FORMATTED,
    PROFILE_DVD_PLUS_R,
    PROFILE_DVD_PLUS_R_DL,
    PROFILE_DVD_PLUS_RW,
    PROFILE_DVD_R,
    PROFILE_DVD_RW_OVERWRITE,
    PROFILE_DVD_RW_SEQUENTIAL,
    CloseFunction,
    DiscInformation,
    DiscStatus,
    Mmc,
    SessionState,
    WriteSpeed,
    profile_name,
)
from .scsi import SECTOR
from .volume import Contents, contents

__all__ = ["BLOCK", "PROFILES", "Place", "Steps", "examine", "write_parameters"]

#: Sectors of an error-correction block of a DVD.
BLOCK = 16
#: The kinds of DVD that are burned.
PROFILES = frozenset(
    {
        PROFILE_DVD_R,
        PROFILE_DVD_RW_OVERWRITE,
        PROFILE_DVD_RW_SEQUENTIAL,
        PROFILE_DVD_PLUS_RW,
        PROFILE_DVD_PLUS_R,
        PROFILE_DVD_PLUS_R_DL,
    }
)


@dataclass(frozen=True, slots=True)
class Steps:
    """What the burn of a DVD does besides writing it."""

    #: DVD-R and DVD-RW: written in one go, their track reserved first; the drive closes them.
    at_once: bool = False
    #: A DVD-RW that holds something, or formatted to be written over: blanked first.
    blank: bool = False
    #: A DVD+RW to format: the sectors of the format (0: none); ``restart``: it was stopped.
    format: int = 0
    restart: bool = False
    #: DVD+R: the ways to close the disc, the next one asked when the drive refuses one.
    finalize: tuple[CloseFunction, ...] = ()
    #: DVD+RW: closing its session stops the background format.
    stop_format: bool = False


@dataclass(frozen=True, slots=True)
class Place:
    """Where a DVD is written, as the engine's ``Target`` says it."""

    track: int
    start: int
    free: int
    speeds: tuple[WriteSpeed, ...]
    rewritable: bool
    steps: Steps


def examine(drive: Mmc, profile: int) -> tuple[Disc, Place | None]:
    """What the DVD of this ``profile`` holds, and where a burn would write; the place is
    ``None`` unless it can be burned. A rewritable disc that holds something has one too: the
    burn asks first."""
    if profile == PROFILE_DVD_PLUS_RW:
        return _plus_rw(drive)
    if profile == PROFILE_DVD_RW_OVERWRITE:
        return _to_blank(drive, profile)
    information = drive.disc_information()
    if profile in (PROFILE_DVD_R, PROFILE_DVD_RW_SEQUENTIAL) and _only_reserved(drive, information):
        # a burn was stopped after it reserved the track, before it wrote: a DVD-RW is blanked
        # and written anew, a DVD-R cannot be reserved again
        if profile == PROFILE_DVD_RW_SEQUENTIAL:
            return _to_blank(drive, profile, empty=True)
        media_id = drive.dvd_media_id(plus=False)
        kind = profile_name(profile)
        return Disc(DiscState.NOT_BLANK, kind=kind, media_id=media_id, reserved=True), None
    if profile == PROFILE_DVD_RW_SEQUENTIAL and information.status is not DiscStatus.BLANK:
        return _to_blank(drive, profile)
    return _sequential(drive, profile, information)


def _sequential(
    drive: Mmc, profile: int, information: DiscInformation
) -> tuple[Disc, Place | None]:
    """A disc that is written from its first sector: DVD+R, DVD-R, blank DVD-RW."""
    kind = profile_name(profile)
    plus = profile in (PROFILE_DVD_PLUS_R, PROFILE_DVD_PLUS_R_DL)
    track = drive.track_information(information.last_track_in_last_session)
    untouched = information.status is DiscStatus.BLANK or (
        information.status is DiscStatus.APPENDABLE
        and information.sessions <= 1
        and information.last_session is SessionState.EMPTY
        and track.number <= 1
    )
    writable = track.next_writable is not None and track.blank and track.free_blocks > 0
    media_id = drive.dvd_media_id(plus=plus)
    if not (untouched and writable):
        return Disc(DiscState.NOT_BLANK, kind=kind, media_id=media_id), None
    assert track.next_writable is not None
    if profile == PROFILE_DVD_PLUS_R_DL:
        steps = Steps(finalize=(CloseFunction.FINALIZE_30MM,))
    elif profile == PROFILE_DVD_PLUS_R:
        steps = Steps(finalize=(CloseFunction.FINALIZE, CloseFunction.FINALIZE_30MM))
    else:
        steps = Steps(at_once=True)
    rewritable = profile == PROFILE_DVD_RW_SEQUENTIAL
    speeds = tuple(drive.write_speeds())
    disc = Disc(
        DiscState.BLANK,
        kind=kind,
        capacity=track.free_blocks * SECTOR,
        media_id=media_id,
        speeds=tuple(speed.kbps for speed in speeds),
        rewritable=rewritable,
    )
    start = max(track.next_writable, track.start)
    return disc, Place(track.number, start, track.free_blocks, speeds, rewritable, steps)


def _only_reserved(drive: Mmc, information: DiscInformation) -> bool:
    """Whether a DVD-R or a DVD-RW holds nothing but a reserved track. An invisible track
    follows it (MMC), so the last track of the session does not tell: each is read."""
    if information.status is DiscStatus.COMPLETE or information.sessions > 1:
        return False
    first, last = information.first_track_in_last_session, information.last_track_in_last_session
    reserved = False
    for number in range(first, last + 1):
        track = drive.track_information(number)
        if not track.blank:
            return False  # something was written
        reserved = reserved or track.reserved
    return reserved


def _plus_rw(drive: Mmc) -> tuple[Disc, Place | None]:
    """A DVD+RW: written over as often as wanted, formatted while it is written when it is new."""
    kind = profile_name(PROFILE_DVD_PLUS_RW)
    capacities = drive.format_capacities()
    if not capacities:
        return Disc(DiscState.NOT_READY, detail="no format capacities"), None
    formatted = capacities[0].kind == FORMATTED
    offered = (line.blocks for line in capacities[1:] if line.kind == FORMAT_DVD_PLUS_RW)
    blocks = next(offered, capacities[0].blocks if formatted else 0)
    if not blocks:
        return Disc(DiscState.UNSUPPORTED, kind=kind, rewritable=True), None
    information = drive.disc_information()
    new = information.background_format == 0 and not formatted
    stopped = information.background_format == 1
    state, label = DiscState.BLANK, ""
    if not new:
        held = contents(drive, blocks)
        if not held.empty:
            state, label = DiscState.OVERWRITABLE, held.name
    steps = Steps(format=blocks if new or stopped else 0, restart=stopped, stop_format=True)
    speeds = tuple(drive.write_speeds())
    disc = Disc(
        state,
        kind=kind,
        capacity=blocks * SECTOR,
        media_id=drive.dvd_media_id(plus=True),
        speeds=tuple(speed.kbps for speed in speeds),
        rewritable=True,
        unformatted=new,
        label=label,
    )
    return disc, Place(1, 0, blocks, speeds, True, steps)


def _to_blank(drive: Mmc, profile: int, empty: bool = False) -> tuple[Disc, Place | None]:
    """A DVD-RW that is blanked before it is written: it holds something, or it was formatted
    to be written over, or its track is reserved. ``empty``: it holds nothing, without reading
    it (a disc that is not written may refuse to be read)."""
    kind = profile_name(profile)
    capacities = drive.format_capacities()
    if not capacities:
        return Disc(DiscState.NOT_READY, detail="no format capacities"), None
    # what a blanked disc takes: what a full or a quick format would give
    full = (
        line.blocks for line in capacities[1:] if line.kind in (FORMAT_FULL, FORMAT_DVD_RW_QUICK)
    )
    current = capacities[0].blocks if capacities[0].kind == FORMATTED else 0
    blocks = max(max(full, default=0), current) or capacities[0].blocks
    if not blocks:
        return Disc(DiscState.UNSUPPORTED, kind=kind, rewritable=True), None
    held = Contents(empty=True) if empty else contents(drive, current or blocks)
    state = DiscState.BLANK if held.empty else DiscState.OVERWRITABLE
    speeds = tuple(drive.write_speeds())
    disc = Disc(
        state,
        kind=kind,
        capacity=blocks * SECTOR,
        media_id=drive.dvd_media_id(plus=False),
        speeds=tuple(speed.kbps for speed in speeds),
        rewritable=True,
        label=held.name,
    )
    return disc, Place(1, 0, blocks, speeds, True, Steps(at_once=True, blank=True))


def write_parameters(page: bytes, *, underrun_protection: bool = True) -> bytes:
    """The write parameters page (05h) of a disc-at-once burn of one data track, from the one
    that the drive gives: the fields that libburn sets."""
    if len(page) < 14 or page[0] & 0x3F != 0x05:
        raise ValueError("not a write parameters page")
    edited = bytearray(page)
    edited[0] = 0x05  # the "parameters saveable" bit cleared
    edited[2] = (0x40 if underrun_protection else 0x00) | 0x02  # disc-at-once, no test write
    edited[3] = 0x05  # no further session; a data track, recorded in increments
    edited[4] = 0x08  # 2048 bytes of data per sector
    edited[5] = 0x00  # no linking
    edited[8] = 0x00  # session format
    edited[10:14] = bytes(4)  # no packet size
    return bytes(edited)
