"""MMC commands: what an optical drive is asked, and what its answers say.

MMC (Multi-Media Commands) is the SCSI command set of CD, DVD and Blu-ray drives. :class:`Mmc`
sends the commands that a burn needs through a :class:`~.scsi.Transport` and reads the answers
into plain values: who the drive is, which disc it holds (its *profile*: ``0041h`` is a BD-R
recorded sequentially, ``0043h`` a BD-RE), whether that disc is blank or formatted, where the
next sector goes (the *next writable address* of its open track), how fast it can be written;
then the formatting of a rewritable disc, the write itself, the flush of the drive's buffer, the
closing of the track and of the disc, and the read-back.

The byte layouts follow the MMC-5 draft (mmc5r04) and were compared with what libburn,
growisofs and dvd+rw-format send. Nothing here decides anything: the order of a burn is in
:mod:`.engine`.

A drive that is busy says so ("becoming ready", "long write in progress"…) and wants to be
asked again: :meth:`Mmc.run` does, for as long as the caller is ready to wait. A drive also
reports once, on whatever command comes next, that its disc changed or that it was reset (*unit
attention*): the command is simply sent again.

No Qt import, nothing of the operating system here.
"""

from __future__ import annotations

import enum
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from .scsi import (
    DEFAULT_TIMEOUT,
    NOT_READY,
    SECTOR,
    UNIT_ATTENTION,
    Buffer,
    ScsiError,
    Sense,
    Transport,
    command_name,
)

__all__ = [
    "BD_1X_KBPS",
    "CERTIFY_FULL",
    "CERTIFY_NONE",
    "CERTIFY_QUICK",
    "FORMATTED",
    "FORMAT_FULL",
    "FORMAT_NO_SPARE_AREAS",
    "FORMAT_SPARE_AREAS",
    "NO_MEDIUM",
    "PROFILE_BD_R",
    "PROFILE_BD_RE",
    "PROFILE_BD_ROM",
    "UNFORMATTED",
    "CloseFunction",
    "Configuration",
    "DiscInformation",
    "DiscStatus",
    "Feature",
    "FormatCapacity",
    "Identity",
    "Mmc",
    "SessionState",
    "TrackInformation",
    "WriteSpeed",
    "profile_name",
]

_LOG = logging.getLogger(__name__)

#: Profiles of the discs that matter here (GET CONFIGURATION, "current profile").
PROFILE_BD_ROM, PROFILE_BD_R, PROFILE_BD_R_RANDOM, PROFILE_BD_RE = 0x40, 0x41, 0x42, 0x43
#: Feature "BD Write": the drive can write BD-R or BD-RE discs.
FEATURE_PROFILE_LIST, FEATURE_BD_WRITE = 0x0000, 0x0041
#: Feature "Formattable": what the drive can check of a disc while it formats it.
FEATURE_FORMATTABLE = 0x0023
#: Formats of a BD-RE, as READ FORMAT CAPACITIES lists them and FORMAT UNIT asks for them: the
#: drive's own full format, with spare areas that take the place of defective blocks, without.
FORMAT_FULL, FORMAT_SPARE_AREAS, FORMAT_NO_SPARE_AREAS = 0x00, 0x30, 0x31
#: Certification of a format with spare areas: none, a check of the whole disc, or of a part.
CERTIFY_NONE, CERTIFY_FULL, CERTIFY_QUICK = 0b00, 0b10, 0b11
#: What the first line of READ FORMAT CAPACITIES says of the disc as it is.
UNFORMATTED, FORMATTED, NO_MEDIUM = 1, 2, 3
#: The nominal speed of a Blu-ray disc, "1×": 36 Mbit/s, in the unit of the drives (1000 bytes
#: per second).
BD_1X_KBPS = 4495.625

#: Seconds a write, a flush or a closing may take before the system gives the command up: a
#: drive calibrates its laser on the first write, and takes its time.
LONG_TIMEOUT = 200.0
#: Seconds allowed to an operation that the drive carries on by itself (flush, closing).
OPERATION_PATIENCE = 3600.0

_PROFILES = {
    0x00: "",
    0x08: "CD-ROM",
    0x09: "CD-R",
    0x0A: "CD-RW",
    0x10: "DVD-ROM",
    0x11: "DVD-R",
    0x12: "DVD-RAM",
    0x13: "DVD-RW",
    0x14: "DVD-RW",
    0x15: "DVD-R DL",
    0x16: "DVD-R DL",
    0x1A: "DVD+RW",
    0x1B: "DVD+R",
    0x2A: "DVD+RW DL",
    0x2B: "DVD+R DL",
    0x40: "BD-ROM",
    0x41: "BD-R",
    0x42: "BD-R",
    0x43: "BD-RE",
    0x50: "HD DVD-ROM",
    0x51: "HD DVD-R",
    0x52: "HD DVD-RAM",
}


def profile_name(profile: int) -> str:
    """The name of a kind of disc, as it is printed on its case; empty when unknown."""
    return _PROFILES.get(profile, "")


class DiscStatus(enum.IntEnum):
    """READ DISC INFORMATION: what can still be done with the disc."""

    BLANK = 0
    APPENDABLE = 1
    COMPLETE = 2
    OTHER = 3  # random access: DVD-RAM, formatted rewritable discs


class SessionState(enum.IntEnum):
    """READ DISC INFORMATION: the state of the last session."""

    EMPTY = 0
    INCOMPLETE = 1
    RESERVED = 2
    COMPLETE = 3


class CloseFunction(enum.IntEnum):
    """CLOSE TRACK SESSION on a BD-R recorded sequentially (MMC-5 6.3.3.6)."""

    TRACK = 0b001  # the track of the given number gets its end
    SESSION = 0b010  # the session is closed; the disc stays appendable
    FINALIZE = 0b110  # the disc is closed: nothing can be added, any reader takes it


@dataclass(frozen=True, slots=True)
class Identity:
    """INQUIRY: who the drive says it is."""

    vendor: str
    product: str
    revision: str
    device_type: int
    removable: bool

    @property
    def optical(self) -> bool:
        """A CD, DVD or Blu-ray drive (peripheral device type 5)."""
        return self.device_type == 0x05


@dataclass(frozen=True, slots=True)
class Feature:
    """A feature of GET CONFIGURATION: something the drive can do; ``current``: with this disc."""

    code: int
    version: int
    persistent: bool
    current: bool
    data: bytes


@dataclass(frozen=True, slots=True)
class Configuration:
    """GET CONFIGURATION: the kind of disc in the drive and everything the drive can do."""

    current_profile: int
    features: Mapping[int, Feature]

    @property
    def profiles(self) -> tuple[int, ...]:
        """The kinds of disc that the drive reads or writes."""
        listed = self.features.get(FEATURE_PROFILE_LIST)
        if listed is None:
            return ()
        data = listed.data
        return tuple(int.from_bytes(data[at : at + 2], "big") for at in range(0, len(data) - 3, 4))

    @property
    def writes_bd(self) -> bool:
        """The drive is a Blu-ray burner."""
        return FEATURE_BD_WRITE in self.features

    @property
    def certifications(self) -> tuple[int, ...]:
        """What FORMAT UNIT may ask to check while it formats a BD-RE, the best first.

        A quick certification when the drive offers one, or says nothing of it. A drive that
        offers a full one only is asked for none first: a full one checks the whole disc, which
        takes about an hour, and defective blocks are replaced by spare ones as they are written
        anyway. The full one comes next, for a drive that insists.
        """
        feature = self.features.get(FEATURE_FORMATTABLE)
        if feature is None or not feature.data or feature.data[0] & 0x02:
            return (CERTIFY_QUICK,)
        if feature.data[0] & 0x01:
            return (CERTIFY_NONE, CERTIFY_FULL)
        return (CERTIFY_NONE,)


@dataclass(frozen=True, slots=True)
class DiscInformation:
    """READ DISC INFORMATION."""

    status: DiscStatus
    last_session: SessionState
    erasable: bool
    sessions: int
    first_track_in_last_session: int
    last_track_in_last_session: int


@dataclass(frozen=True, slots=True)
class TrackInformation:
    """READ TRACK INFORMATION: a track, and where it can be written."""

    number: int
    session: int
    damaged: bool
    blank: bool
    reserved: bool
    #: First sector of the track.
    start: int
    #: Where the next write must go; ``None``: the track takes no more data.
    next_writable: int | None
    #: Sectors that can still be written in the track.
    free_blocks: int
    #: Sectors of the track.
    size: int


@dataclass(frozen=True, slots=True)
class WriteSpeed:
    """A speed at which the drive writes the disc it holds (GET PERFORMANCE, type 03h)."""

    #: Thousands of bytes per second.
    kbps: int
    read_kbps: int
    #: Last sector that this speed applies to.
    end_lba: int
    #: Rotation control of the descriptor (0: the drive's default).
    rotation: int = 0
    exact: bool = False

    @property
    def factor(self) -> float:
        """The speed as a multiple of the nominal speed of a Blu-ray disc ("6×")."""
        return self.kbps / BD_1X_KBPS


@dataclass(frozen=True, slots=True)
class FormatCapacity:
    """A line of READ FORMAT CAPACITIES: sectors, and what they are the capacity of."""

    blocks: int
    #: For the first line: :data:`UNFORMATTED` or blank, :data:`FORMATTED`, :data:`NO_MEDIUM`;
    #: for the others, the format type that would give this capacity.
    kind: int
    #: For the others, what the format type takes with it (a BD-RE with spare areas: their size).
    parameter: int


class Mmc:
    """The MMC commands of a burn, sent to one drive.

    ``sleep`` and ``clock`` are replaced by the tests, which wait for nothing.
    """

    def __init__(
        self,
        transport: Transport,
        *,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.transport = transport
        self._sleep = sleep
        self._clock = clock

    # ------------------------------------------------------------------ carrying a command
    def run(
        self,
        cdb: bytes,
        *,
        data_in: int = 0,
        data_out: Buffer | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        patience: float = 0.0,
    ) -> bytes:
        """Sends a command; a drive that is busy is asked again for ``patience`` seconds.

        A unit attention is the drive saying, once, that something changed: the command is sent
        again, three times at most. Raises :class:`~.scsi.ScsiError` with the last refusal.
        """
        started = self._clock()
        attentions, nap = 0, 0.01
        while True:
            try:
                return self.transport.execute(
                    cdb, data_in=data_in, data_out=data_out, timeout=timeout
                )
            except ScsiError as exc:
                sense = exc.sense
                if not exc.busy and sense.key == UNIT_ATTENTION and attentions < 3:
                    attentions += 1
                    _LOG.debug("%s, sent again", exc)
                    continue
                waiting = exc.busy or sense.not_ready_yet
                if not waiting or self._clock() - started >= patience:
                    raise
            self._sleep(nap)
            nap = min(nap * 2, 0.25)

    def wait_until_ready(
        self,
        patience: float = OPERATION_PATIENCE,
        *,
        progress: Callable[[float | None], None] | None = None,
    ) -> None:
        """Waits for the end of what the drive is doing by itself: a flush, a closing, a load.

        The drive is asked "are you ready?" four times a second; ``progress`` receives how far
        it says it is (0 to 1), or ``None`` when it does not say. Raises
        :class:`~.scsi.ScsiError` if it answers anything else than "not yet", or still "not yet"
        after ``patience`` seconds.
        """
        started = self._clock()
        said: tuple[int, int, int] | None = None
        self._sleep(0.1)
        while True:
            try:
                self.transport.execute(bytes(6), timeout=DEFAULT_TIMEOUT)  # TEST UNIT READY
            except ScsiError as exc:
                sense = exc.sense
                busy = (
                    exc.busy
                    or sense.not_ready_yet
                    or sense.key == UNIT_ATTENTION
                    or sense.is_(NOT_READY, 0x04, 0x00)
                )
                if not busy or self._clock() - started >= patience:
                    raise
                if sense.code != said:  # the journal keeps what the drive says it is doing
                    said = sense.code
                    _LOG.debug("after %.1f s: %s", self._clock() - started, sense.describe())
                if progress is not None:
                    progress(sense.progress)
            else:
                waited = self._clock() - started
                if waited >= 2.0:
                    _LOG.info("the drive was ready again after %.0f s", waited)
                return
            self._sleep(0.25)

    # ------------------------------------------------------------------ the drive
    def inquiry(self) -> Identity:
        data = self.run(bytes([0x12, 0, 0, 0, 36, 0]), data_in=36)
        if len(data) < 36:
            data = data + bytes(36 - len(data))
        return Identity(
            vendor=_text(data[8:16]),
            product=_text(data[16:32]),
            revision=_text(data[32:36]),
            device_type=data[0] & 0x1F,
            removable=bool(data[1] & 0x80),
        )

    def test_unit_ready(self) -> None:
        """Raises :class:`~.scsi.ScsiError` when the drive is not ready: no disc, loading…"""
        self.run(bytes(6))

    def configuration(self) -> Configuration:
        """The profile of the disc in the drive and all the features of the drive."""
        head = self._configuration(8)
        announced = int.from_bytes(head[0:4], "big") + 4
        size = max(8, min(announced, 0xFFFE))
        size += size % 2
        data = self._configuration(size) if size > 8 else head
        features: dict[int, Feature] = {}
        position, end = 8, min(len(data), announced)
        while position + 4 <= end:
            code = int.from_bytes(data[position : position + 2], "big")
            flags, extra = data[position + 2], data[position + 3]
            features[code] = Feature(
                code=code,
                version=(flags >> 2) & 0x0F,
                persistent=bool(flags & 0x02),
                current=bool(flags & 0x01),
                data=bytes(data[position + 4 : position + 4 + extra]),
            )
            position += 4 + extra
        profile = int.from_bytes(data[6:8], "big") if len(data) >= 8 else 0
        return Configuration(current_profile=profile, features=features)

    def _configuration(self, size: int) -> bytes:
        cdb = bytes([0x46, 0x00, 0, 0, 0, 0, 0, size >> 8, size & 0xFF, 0])
        return self.run(cdb, data_in=size, patience=5.0)

    # ------------------------------------------------------------------ the disc
    def disc_information(self) -> DiscInformation:
        data = self.run(bytes([0x51, 0, 0, 0, 0, 0, 0, 0, 34, 0]), data_in=34, patience=5.0)
        if len(data) < 12:
            raise _short(bytes([0x51]), data)
        return DiscInformation(
            status=DiscStatus(data[2] & 0x03),
            last_session=SessionState((data[2] >> 2) & 0x03),
            erasable=bool(data[2] & 0x10),
            sessions=(data[9] << 8) | data[4],
            first_track_in_last_session=(data[10] << 8) | data[5],
            last_track_in_last_session=(data[11] << 8) | data[6],
        )

    def track_information(self, track: int) -> TrackInformation:
        """READ TRACK INFORMATION for the track of this number."""
        cdb = bytes([0x52, 0x01, *track.to_bytes(4, "big"), 0, 0, 36, 0])
        data = self.run(cdb, data_in=36, patience=5.0)
        if len(data) < 28:
            raise _short(cdb, data)
        number, session = data[2], data[3]
        if len(data) >= 34:
            number |= data[32] << 8
            session |= data[33] << 8
        start = int.from_bytes(data[8:12], "big")
        writable = int.from_bytes(data[12:16], "big") if data[7] & 0x01 else None
        return TrackInformation(
            number=number,
            session=session,
            damaged=bool(data[5] & 0x20),
            blank=bool(data[6] & 0x40),
            reserved=bool(data[6] & 0x80),
            start=start,
            next_writable=writable,
            free_blocks=int.from_bytes(data[16:20], "big"),
            size=int.from_bytes(data[24:28], "big"),
        )

    def read_capacity(self) -> tuple[int, int]:
        """READ CAPACITY: the sectors that can be read, and the size of one."""
        data = self.run(bytes([0x25, 0, 0, 0, 0, 0, 0, 0, 0, 0]), data_in=8, patience=5.0)
        if len(data) < 8:
            raise _short(bytes([0x25]), data)
        last, size = int.from_bytes(data[0:4], "big"), int.from_bytes(data[4:8], "big")
        return (0 if last == 0 else last + 1), size

    def format_capacities(self) -> list[FormatCapacity]:
        """READ FORMAT CAPACITIES: the capacity of the disc as it is, then those it could be
        formatted to."""
        size = 4 + 8 * 32
        cdb = bytes([0x23, 0, 0, 0, 0, 0, 0, size >> 8, size & 0xFF, 0])
        data = self.run(cdb, data_in=size, patience=5.0)
        if len(data) < 12:
            return []
        end = min(len(data), 4 + data[3])
        found = [
            FormatCapacity(
                blocks=int.from_bytes(data[4:8], "big"),
                kind=data[8] & 0x03,
                parameter=int.from_bytes(data[9:12], "big"),
            )
        ]
        for at in range(12, end - 7, 8):
            found.append(
                FormatCapacity(
                    blocks=int.from_bytes(data[at : at + 4], "big"),
                    kind=data[at + 4] >> 2,
                    parameter=int.from_bytes(data[at + 5 : at + 8], "big"),
                )
            )
        return found

    def media_id(self) -> str:
        """Who made the disc, as the disc says it ("VERBAT-IMe-000"); empty when it does not.

        READ DISC STRUCTURE, format 00h of a BD: the first disc information unit, which holds
        the manufacturer (6 characters) and the media type (3) of a recordable disc.
        """
        size = 4 + 4096
        cdb = bytes([0xAD, 0x01, 0, 0, 0, 0, 0, 0x00, size >> 8, size & 0xFF, 0, 0])
        try:
            data = self.run(cdb, data_in=size, patience=5.0)
        except ScsiError:
            return ""
        unit = data[4:]
        if len(unit) < 112 or unit[0:2] != b"DI":
            return ""
        maker, kind = _text(unit[100:106]), _text(unit[106:109])
        if not maker:
            return ""
        return f"{maker}-{kind}-{unit[111]:03d}" if kind else maker

    # ------------------------------------------------------------------ speed
    def write_speeds(self) -> list[WriteSpeed]:
        """The speeds at which the drive writes this disc, fastest first; empty when the drive
        does not tell (GET PERFORMANCE refused)."""
        count = 64
        size = 8 + 16 * count
        cdb = bytes([0xAC, 0x00, 0, 0, 0, 0, 0, 0, count >> 8, count & 0xFF, 0x03, 0])
        try:
            data = self.run(cdb, data_in=size, patience=5.0)
        except ScsiError as exc:
            _LOG.debug("%s", exc)
            return []
        if len(data) < 8:
            return []
        end = min(len(data), int.from_bytes(data[0:4], "big") + 4)
        speeds: dict[int, WriteSpeed] = {}
        for at in range(8, end - 15, 16):
            kbps = int.from_bytes(data[at + 12 : at + 16], "big")
            if kbps <= 0 or kbps in speeds:
                continue
            speeds[kbps] = WriteSpeed(
                kbps=kbps,
                read_kbps=int.from_bytes(data[at + 8 : at + 12], "big"),
                end_lba=int.from_bytes(data[at + 4 : at + 8], "big"),
                rotation=(data[at] >> 3) & 0x03,
                exact=bool(data[at] & 0x02),
            )
        return sorted(speeds.values(), key=lambda speed: -speed.kbps)

    def set_write_speed(self, speed: WriteSpeed) -> None:
        """SET STREAMING: asks the drive to write at ``speed``, one of :meth:`write_speeds`.

        The performance descriptor is the one libburn sends: default rotation control, the
        sectors from 0 to the end that the speed applies to, sizes per 1000 ms.
        """
        descriptor = bytearray(28)
        descriptor[8:12] = speed.end_lba.to_bytes(4, "big")
        descriptor[12:16] = speed.read_kbps.to_bytes(4, "big")
        descriptor[16:20] = (1000).to_bytes(4, "big")
        descriptor[20:24] = speed.kbps.to_bytes(4, "big")
        descriptor[24:28] = (1000).to_bytes(4, "big")
        cdb = bytes([0xB6, 0, 0, 0, 0, 0, 0, 0, 0x00, 0, len(descriptor), 0])
        self.run(cdb, data_out=bytes(descriptor), patience=5.0)

    # ------------------------------------------------------------------ formatting
    def format_unit(self, blocks: int, kind: int, *, subtype: int = 0, parameter: int = 0) -> None:
        """FORMAT UNIT: formats a rewritable disc to ``blocks`` sectors in the format ``kind``,
        one that :meth:`format_capacities` offers with its ``parameter``. What the disc holds is
        lost. The command returns at once (Immed); :meth:`wait_until_ready` follows the work."""
        descriptor = blocks.to_bytes(4, "big") + bytes([(kind << 2) | subtype])
        descriptor += parameter.to_bytes(3, "big")
        # the list header: "format options valid" and "immediately", then one descriptor
        data = bytes([0, 0x82, 0, len(descriptor)]) + descriptor
        cdb = bytes([0x04, 0x11, 0, 0, 0, 0])  # a parameter list follows, format code 1
        self._logged(cdb, data_out=data, timeout=LONG_TIMEOUT, patience=LONG_TIMEOUT)

    # ------------------------------------------------------------------ writing
    def write(self, lba: int, data: Buffer, *, patience: float = LONG_TIMEOUT) -> None:
        """WRITE(10): whole sectors, at ``lba``. A drive whose buffer is full says "long write
        in progress": the same sectors are sent again, until it takes them."""
        blocks, rest = divmod(len(data), SECTOR)
        if rest or not 0 < blocks <= 0xFFFF:
            raise ValueError("a write takes whole sectors, 65535 at most")
        cdb = bytes([0x2A, 0, *lba.to_bytes(4, "big"), 0, blocks >> 8, blocks & 0xFF, 0])
        self.run(cdb, data_out=data, timeout=LONG_TIMEOUT, patience=patience)

    def synchronize_cache(self) -> None:
        """SYNCHRONIZE CACHE: what the drive still holds in its buffer goes to the disc. The
        command returns at once (Immed); :meth:`wait_until_ready` follows the work."""
        cdb = bytes([0x35, 0x02, 0, 0, 0, 0, 0, 0, 0, 0])
        self._logged(cdb, timeout=LONG_TIMEOUT, patience=LONG_TIMEOUT)

    def close(self, function: CloseFunction, track: int = 0) -> None:
        """CLOSE TRACK SESSION: closes a track, the session or the disc. The command returns at
        once (Immed); :meth:`wait_until_ready` follows the work."""
        cdb = bytes([0x5B, 0x01, int(function), 0, track >> 8, track & 0xFF, 0, 0, 0, 0])
        self._logged(cdb, timeout=LONG_TIMEOUT, patience=LONG_TIMEOUT)

    # ------------------------------------------------------------------ reading
    def read(self, lba: int, blocks: int) -> bytes:
        """READ(10): ``blocks`` sectors from ``lba``."""
        if not 0 < blocks <= 0xFFFF:
            raise ValueError("a read takes 1 to 65535 sectors")
        cdb = bytes([0x28, 0, *lba.to_bytes(4, "big"), 0, blocks >> 8, blocks & 0xFF, 0])
        size = blocks * SECTOR
        data = self.run(cdb, data_in=size, timeout=LONG_TIMEOUT, patience=60.0)
        if len(data) != size:
            raise _short(cdb, data)
        return data

    # ------------------------------------------------------------------ the tray
    def prevent_removal(self, prevent: bool) -> None:
        """PREVENT ALLOW MEDIUM REMOVAL: locks or unlocks the eject button."""
        self._logged(bytes([0x1E, 0, 0, 0, 0x01 if prevent else 0x00, 0]), patience=5.0)

    def eject(self) -> None:
        """START STOP UNIT: opens the tray."""
        self._logged(bytes([0x1B, 0, 0, 0, 0x02, 0]), timeout=LONG_TIMEOUT, patience=10.0)

    def _logged(
        self,
        cdb: bytes,
        *,
        data_out: Buffer | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        patience: float,
    ) -> None:
        """A command that changes something: the journal keeps it, with the data it sends."""
        sent = cdb.hex(" ")
        if data_out is not None:
            sent += " / " + bytes(data_out).hex(" ")
        try:
            self.run(cdb, data_out=data_out, timeout=timeout, patience=patience)
        except ScsiError as exc:
            _LOG.info("%s — %s", sent, exc)
            raise
        _LOG.info("%s — %s: done", sent, command_name(cdb))


def _text(raw: bytes) -> str:
    """An identification field: ASCII padded with spaces; anything else is dropped."""
    return "".join(chr(byte) for byte in raw if 0x20 <= byte < 0x7F).strip()


def _short(cdb: bytes, data: bytes) -> ScsiError:
    """The drive answered less than the command promises: nothing can be read from it."""
    _LOG.info("%s: answer of %d bytes, too short", command_name(cdb), len(data))
    return ScsiError(cdb, Sense(0x04, 0x44, 0x00))
