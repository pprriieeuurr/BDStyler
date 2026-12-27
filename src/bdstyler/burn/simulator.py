"""A burner of Blu-ray discs and of DVD that exists in memory only.

:class:`SimulatedDrive` is a :class:`~.scsi.Transport`: it takes the commands of a burn and
answers as a drive does, with a disc that is written in memory. The tests burn on it — a disc
that fails is not lost —, and what it answers follows, byte for byte, what a real drive
answered (an HL-DT-ST BU40N holding a blank BD-R; ``tests/burn/data``).

It keeps the rules that a real BD-R enforces: a sector is written once, at the next writable
address and nowhere else; a closed session takes nothing more; a finalized disc neither. A BD-RE
(``profile=0x43``) is formatted, then written over anywhere, in whole error-correction blocks; it
is never closed, and it offers the formats that the real drive offered for a new one.

The recordable DVD keep the rules of MMC-5 (none was tried on the real drive): a DVD+R (0x1B, DL
0x2B) is written from its start and closed; a DVD+RW (0x1A) is formatted while it is written and
its format stopped by closing its session; a DVD-R (0x11) or a DVD-RW (0x14) takes a write only
once its write parameters ask for a disc-at-once and its track is reserved, and closes the disc
when its buffer is flushed; a DVD-RW is blanked (0x13, formatted to be written over, becomes
0x14). Their writes go by blocks of 16 sectors. What makes
a burn fail can be asked of it: a drive whose buffer is full for a while
(``busy_writes``), an operation that takes time to end (``settle_polls``), a sector that cannot
be written (``fail_write_at``) or read (``fail_read_at``), one that reads back differently
(``corrupt_sector``), a drive held by another program (``in_use``) — and what the real drive of
the trials did at its top speed: a closing answered "done" and not recorded
(``forgets_closing_above``), a write never answered (``stalls_above``), a closed disc that is
read only once it is loaded again (``stale_until_reload``), with a tray that closes by itself
(``motor_tray``) or that a hand pushes back (``hand_closes_after``) — with another disc in it
(``replaced_after``, :meth:`SimulatedDrive.new_disc`).

Two smaller helpers stand beside it: :class:`RecordedDrive` answers what a real drive answered
to the same commands, and nothing else — what was recorded during the trials is read by the
tests through it —, and :class:`SimulatedClock` is a clock on which nothing is waited for.

No Qt import, nothing of the operating system here.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import ClassVar

from .mmc import (
    PROFILE_BD_R,
    PROFILE_BD_RE,
    PROFILE_BD_ROM,
    PROFILE_DVD_PLUS_R,
    PROFILE_DVD_PLUS_R_DL,
    PROFILE_DVD_PLUS_RW,
    PROFILE_DVD_R,
    PROFILE_DVD_RW_OVERWRITE,
    PROFILE_DVD_RW_SEQUENTIAL,
    WriteSpeed,
)
from .scsi import (
    DEFAULT_TIMEOUT,
    ILLEGAL_REQUEST,
    MEDIUM_ERROR,
    NOT_READY,
    SECTOR,
    UNIT_ATTENTION,
    Buffer,
    ScsiError,
    Sense,
    TransportError,
    command_name,
)

__all__ = [
    "BD25_SECTORS",
    "DVD5_SECTORS",
    "DVD9_SECTORS",
    "RecordedDrive",
    "SimulatedClock",
    "SimulatedDrive",
]

#: Sectors of a blank single-layer BD-R that was never formatted.
BD25_SECTORS = 12_219_392
#: Sectors of a DVD of one layer and of two, as the DVD+R and DVD+R DL give them.
DVD5_SECTORS, DVD9_SECTORS = 2_295_104, 4_173_824
#: Sectors of an error-correction block of a DVD.
_BLOCK = 16
#: Sectors of an error-correction block: a closed track ends on one.
_CLUSTER = 32
#: What the drive of the trials offered for a new single-layer BD-RE: format type, sectors of the
#: disc once formatted so, and the parameter of the line (spare areas in blocks, or the size of a
#: sector).
_BD_RE_FORMATS = (
    (0x00, 11_826_176, 12_288),
    (0x30, 11_826_176, 12_288),
    (0x30, 11_564_032, 20_480),
    (0x30, 12_088_320, 4_096),
    (0x31, BD25_SECTORS, SECTOR),
)

_DEFAULT_SPEEDS = (
    WriteSpeed(kbps=26976, read_kbps=26976, end_lba=BD25_SECTORS - 1, rotation=1),
    WriteSpeed(kbps=17984, read_kbps=26976, end_lba=BD25_SECTORS - 1, rotation=1),
    WriteSpeed(kbps=8992, read_kbps=26976, end_lba=BD25_SECTORS - 1, rotation=0),
)
_DVD_SPEEDS = (
    WriteSpeed(kbps=11080, read_kbps=22160, end_lba=DVD5_SECTORS - 1, rotation=1),
    WriteSpeed(kbps=5540, read_kbps=22160, end_lba=DVD5_SECTORS - 1, rotation=1),
    WriteSpeed(kbps=3324, read_kbps=22160, end_lba=DVD5_SECTORS - 1, rotation=0),
)
_MINUS = frozenset({PROFILE_DVD_R, PROFILE_DVD_RW_SEQUENTIAL})
_PLUS_R = frozenset({PROFILE_DVD_PLUS_R, PROFILE_DVD_PLUS_R_DL})
#: DVD written anywhere, once formatted.
_DVD_OVERWRITTEN = frozenset({PROFILE_DVD_PLUS_RW, PROFILE_DVD_RW_OVERWRITE})
_DVD_RW = frozenset({PROFILE_DVD_RW_OVERWRITE, PROFILE_DVD_RW_SEQUENTIAL})
_DVD = _MINUS | _PLUS_R | _DVD_OVERWRITTEN
#: Kinds of disc that the simulated drive says it handles (GET CONFIGURATION, profile list).
_PROFILES = (0x43, 0x42, 0x41, 0x40, 0x2B, 0x1B, 0x1A, 0x14, 0x13, 0x11, 0x10, 0x0A, 0x09, 0x08)


class SimulatedClock:
    """A clock for a simulated burn: it advances a little each time it is read, and at once
    when it is asked to sleep. Nothing is waited for."""

    def __init__(self) -> None:
        self.now = 0.0
        #: Seconds that were slept in all.
        self.slept = 0.0

    def __call__(self) -> float:
        self.now += 0.001
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds
        self.slept += seconds


class RecordedDrive:
    """A drive that answers what a real one answered to the same commands, and nothing else.

    ``exchanges``: each command as hexadecimal (``"cdb"``) with what the drive answered
    (``"answer"``, hexadecimal) or refused (``"sense"``: ``"5/24/00"``). A command that was not
    recorded raises ``KeyError``: whoever replays the recording asked something else.
    """

    max_transfer = 64 * 1024

    def __init__(self, exchanges: Iterable[Mapping[str, str]]) -> None:
        self._answers: dict[bytes, bytes | Sense] = {}
        for exchange in exchanges:
            cdb = bytes.fromhex(exchange["cdb"])
            if "sense" in exchange:
                key, asc, ascq = (int(part, 16) for part in exchange["sense"].split("/"))
                self._answers[cdb] = Sense(key, asc, ascq)
            else:
                self._answers[cdb] = bytes.fromhex(exchange["answer"])
        #: Every command received, in order.
        self.commands: list[bytes] = []

    def execute(
        self,
        cdb: bytes,
        *,
        data_in: int = 0,
        data_out: Buffer | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> bytes:
        self.commands.append(bytes(cdb))
        try:
            answer = self._answers[bytes(cdb)]
        except KeyError:
            raise KeyError(f"not recorded: {command_name(cdb)} {bytes(cdb).hex()}") from None
        if isinstance(answer, Sense):
            raise ScsiError(cdb, answer)
        return answer[:data_in]

    def claim(self) -> None:
        raise TransportError("a recording is not burned on", denied=True)

    def release(self) -> None:
        return None

    def close(self) -> None:
        return None


@dataclass(slots=True)
class _Track:
    start: int
    #: Sectors written.
    written: int = 0
    closed: bool = False
    session: int = 1


@dataclass(slots=True)
class SimulatedDrive:
    """A burner and its disc, in memory. Every field can be set by a test."""

    #: The kind of disc in the drive (0: none); ``loaded``: a disc is in, tray closed.
    profile: int = PROFILE_BD_R
    loaded: bool = True
    #: Sectors of the disc; 0: those of its kind.
    capacity: int = 0
    #: The drive burns Blu-ray discs; the drive burns DVD.
    burner: bool = True
    burns_dvd: bool = True
    vendor: str = "BDSTYLER"
    product: str = "SIMULATED BD-R"
    revision: str = "1.00"
    media_id: tuple[str, str, int] = ("BDSTYL", "SIM", 0)
    speeds: tuple[WriteSpeed, ...] = _DEFAULT_SPEEDS
    max_transfer: int = 64 * 1024

    # what goes wrong
    #: Another program holds the drive: :meth:`claim` is refused.
    in_use: bool = False
    #: Writes that the drive refuses first with "long write in progress" (its buffer is full).
    busy_writes: int = 0
    #: "Not ready yet" answers after a flush or a closing, before the drive is ready again.
    settle_polls: int = 2
    #: "Unit attention" answers to come: the disc was changed, the drive was reset.
    attentions: int = 0
    #: "Becoming ready" answers to come: the drive is looking at its disc.
    loading_polls: int = 0
    #: Sector whose write fails with a write error; whose read fails; that reads back altered.
    fail_write_at: int | None = None
    fail_read_at: int | None = None
    corrupt_sector: int | None = None
    #: The drive refuses SET STREAMING.
    refuse_speed: bool = False
    #: Speed (thousands of bytes per second) above which the drive answers "done" to the
    #: closing of a session or of the disc and records nothing.
    forgets_closing_above: int | None = None
    #: Speed above which the drive never answers a write: the system gives the command up.
    stalls_above: int | None = None
    #: Once a session or the disc is closed, the drive refuses to read until the disc is loaded
    #: again (tray opened, then closed).
    stale_until_reload: bool = False
    #: Once its disc is closed, the drive calls it a BD-ROM, as the drive of the trials does.
    rom_once_closed: bool = True
    #: The tray closes by itself when asked (a desktop drive); a slim drive waits for a hand.
    motor_tray: bool = True
    #: "Are you ready?" questions after which a hand pushes back an open tray; ``None``: never.
    hand_closes_after: int | None = None
    #: The same, but the hand has put another disc in, a blank one (:meth:`new_disc`).
    replaced_after: int | None = None
    #: Seconds that a megabyte takes to be written or read (0: no waiting).
    seconds_per_megabyte: float = 0.0

    # a BD-RE
    #: It was formatted; ``False``: a new one.
    formatted: bool = True
    #: Its sectors once formatted.
    formatted_blocks: int = 11_826_176
    #: The drive checks a disc quickly while it formats it (feature "Formattable").
    quick_certification: bool = True
    #: Format types that the drive refuses.
    refused_formats: tuple[int, ...] = ()
    #: Certifications (format sub-types) that the drive refuses for its spare areas.
    refused_certifications: tuple[int, ...] = ()
    #: "Format in progress" answers while the disc is formatted.
    format_polls: int = 3
    #: The sectors that were never written cannot be read.
    blank_reads_fail: bool = False
    #: Every format asked: (type, sub-type, sectors, parameter).
    formats_asked: list[tuple[int, int, int, int]] = field(default_factory=list)

    # a DVD
    #: A DVD+RW formatted: how far its background format is (1 stopped, 2 running, 3 done).
    background_format: int = 3
    #: Close functions that the drive refuses ("invalid field").
    refused_closes: tuple[int, ...] = ()
    #: The disc holds the calibration of a laser power already.
    calibrated: bool = False
    #: The sense that SEND OPC answers with, as (key, asc, ascq); ``None``: it calibrates.
    calibration_error: tuple[int, int, int] | None = None
    #: The drive blanks a DVD-RW.
    refuses_blank: bool = False
    #: The write type that the last MODE SELECT asked (2: disc-at-once).
    write_type: int | None = None
    #: The mode page that the last MODE SELECT sent.
    write_page: bytes = b""
    #: Sectors of the track reserved on a DVD-R or a DVD-RW.
    reserved_blocks: int | None = None
    #: Calibrations and blankings done; a disc-at-once closed before its end.
    calibrations: int = 0
    blankings: int = 0
    closed_short: bool = False

    # what happened
    data: bytearray = field(default_factory=bytearray)
    tracks: list[_Track] = field(default_factory=lambda: [_Track(start=0)])
    #: Sessions that are closed.
    closed_sessions: int = 0
    finalized: bool = False
    locked: bool = False
    claimed: bool = False
    closed: bool = False
    ejected: bool = False
    #: The speed asked by the last SET STREAMING, in thousands of bytes per second.
    speed: int | None = None
    #: Every speed asked, in order.
    speeds_asked: list[int] = field(default_factory=list)
    #: Every command received, in order.
    commands: list[bytes] = field(default_factory=list)
    #: The method that answers each command, by operation code.
    _handlers: ClassVar[dict[int, str]]
    #: Times the tray was opened.
    ejections: int = 0
    _settling: int = 0
    _formatting: int = 0
    _stale: bool = False
    _open_polls: int = 0

    def __post_init__(self) -> None:
        dvd = self.profile in _DVD
        if not self.capacity:
            layers = DVD9_SECTORS if self.profile == PROFILE_DVD_PLUS_R_DL else DVD5_SECTORS
            self.capacity = layers if dvd else BD25_SECTORS
        if dvd and self.speeds is _DEFAULT_SPEEDS:
            self.speeds = _DVD_SPEEDS
        if dvd and self.formatted_blocks == 11_826_176:
            self.formatted_blocks = self.capacity

    # ------------------------------------------------------------------ the transport
    def claim(self) -> None:
        if self.in_use:
            raise TransportError("the simulated drive is held by another program", in_use=True)
        self.claimed = True

    def release(self) -> None:
        self.claimed = False

    def close(self) -> None:
        self.release()
        self.closed = True

    def execute(
        self,
        cdb: bytes,
        *,
        data_in: int = 0,
        data_out: Buffer | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> bytes:
        if self.closed:
            raise TransportError("the simulated drive is closed")
        self.commands.append(bytes(cdb))
        size = data_in or (len(data_out) if data_out is not None else 0)
        if size > self.max_transfer:
            raise TransportError("more data than one command may carry", code=87)
        operation = cdb[0]
        name = self._handlers.get(operation)
        if name is None:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x20)
        if operation not in _ALWAYS_ANSWERED:
            if self.attentions > 0:
                self.attentions -= 1
                raise self._refuse(cdb, UNIT_ATTENTION, 0x28)
            if operation not in _WITHOUT_DISC:
                self._ready(cdb)
        handler: Callable[[bytes, bytes], bytes] = getattr(self, name)
        answer = handler(cdb, bytes(data_out) if data_out is not None else b"")
        return answer[:data_in]

    # ------------------------------------------------------------------ helpers
    def _refuse(self, cdb: bytes, key: int, asc: int, ascq: int = 0) -> ScsiError:
        return ScsiError(cdb, Sense(key, asc, ascq))

    def _ready(self, cdb: bytes) -> None:
        """Raises what a drive answers while it cannot serve a command about its disc."""
        if self.ejected and (self.hand_closes_after is not None or self.replaced_after is not None):
            self._open_polls += 1
            if self.replaced_after is not None and self._open_polls > self.replaced_after:
                self.new_disc()  # a hand changed the disc and pushed the tray back
            elif self.hand_closes_after is not None and self._open_polls > self.hand_closes_after:
                self.ejected = False  # a hand pushed the tray back
        if not self.loaded or self.ejected:
            raise self._refuse(cdb, NOT_READY, 0x3A, 0x02 if self.ejected else 0x01)
        if self.loading_polls > 0:
            self.loading_polls -= 1
            raise self._refuse(cdb, NOT_READY, 0x04, 0x01)
        if self._settling > 0:
            self._settling -= 1
            raise ScsiError(cdb, Sense(NOT_READY, 0x04, 0x08, progress=0.5))
        if self._formatting > 0:
            done = 1.0 - self._formatting / (self.format_polls + 1)
            self._formatting -= 1
            raise ScsiError(cdb, Sense(NOT_READY, 0x04, 0x04, progress=done))

    def new_disc(self) -> None:
        """Puts a new blank disc in the drive, its tray closed, as a hand does after an eject.

        What was written, the sessions and the closing are forgotten; the kind, the size and the
        media id stay — two discs of one make read the same, which is the worst case for who
        wants to tell them apart. The commands, the ejections and the speeds asked, which are
        what the drive was asked, stay too.
        """
        self.data = bytearray()
        self.tracks = [_Track(start=0)]
        self.closed_sessions = 0
        self.finalized = False
        self.ejected = False
        self._stale = False
        self._settling = 0
        self.reserved_blocks = None
        self.closed_short = False

    @property
    def open_track(self) -> _Track:
        return self.tracks[-1]

    @property
    def invisible_start(self) -> int | None:
        """Where the invisible track of a DVD-R or a DVD-RW with a reserved track starts: after
        the reserved area, as MMC has it; ``None`` when there is none."""
        if self.profile not in _MINUS or self.finalized or self.reserved_blocks is None:
            return None
        return self.reserved_blocks if self.reserved_blocks < self.capacity else None

    @property
    def next_writable(self) -> int:
        track = self.open_track
        return track.start + track.written

    @property
    def recorded(self) -> int:
        """Sectors that READ CAPACITY counts: everything up to the last closed session."""
        closed = [track for track in self.tracks if track.session <= self.closed_sessions]
        return max((track.start + track.written for track in closed), default=0)

    @property
    def readable(self) -> int:
        """Sectors that can be read: everything up to the last closed track, whether its
        session is closed or not (the real drive does so)."""
        closed = [track for track in self.tracks if track.closed]
        return max((track.start + track.written for track in closed), default=0)

    @property
    def current_speed(self) -> int:
        """The speed in use: the one asked last, the fastest one otherwise."""
        if self.speed is not None:
            return self.speed
        return max((speed.kbps for speed in self.speeds), default=0)

    @property
    def image(self) -> bytes:
        """Everything that was written, from the first sector."""
        return bytes(self.data)

    def _wait(self, size: int) -> None:
        if self.seconds_per_megabyte > 0:
            time.sleep(self.seconds_per_megabyte * size / 1e6)

    # ------------------------------------------------------------------ the drive
    def _test_unit_ready(self, cdb: bytes, data: bytes) -> bytes:
        return b""

    def _inquiry(self, cdb: bytes, data: bytes) -> bytes:
        answer = bytearray(36)
        answer[0], answer[1], answer[2], answer[3], answer[4] = 0x05, 0x80, 0x00, 0x32, 0x5B
        answer[8:16] = self.vendor.encode("ascii")[:8].ljust(8)
        answer[16:32] = self.product.encode("ascii")[:16].ljust(16)
        answer[32:36] = self.revision.encode("ascii")[:4].ljust(4)
        return bytes(answer)

    def _configuration(self, cdb: bytes, data: bytes) -> bytes:
        present = self.loaded and not self.ejected
        profile = self.profile if present else 0
        if profile == PROFILE_BD_R and self.finalized and self.rom_once_closed:
            profile = PROFILE_BD_ROM
        profiles = b"".join(
            code.to_bytes(2, "big") + bytes([0x01 if code == profile else 0x00, 0])
            for code in _PROFILES
            if self.burner or code not in (0x41, 0x42, 0x43)
        )
        features = _feature(0x0000, 0x03, profiles)
        features += _feature(0x0001, 0x0B, bytes([0, 0, 0, 0x07, 0x01, 0, 0, 0]))
        certifications = 0x09 | (0x02 if self.quick_certification else 0)
        formattable = certifications if profile == PROFILE_BD_RE else 0x08
        features += _feature(
            0x0023, 0x09 if profile in (0x41, 0x42, 0x43) else 0x08, bytes([formattable]) + bytes(7)
        )
        if self.burns_dvd:
            # as the drive of the trials lists them: DVD+RW, DVD+R, DVD-R/-RW, DVD+R DL
            for code, first in ((0x002A, 0x01), (0x002B, 0x01), (0x002F, 0x4E), (0x003B, 0x01)):
                features += _feature(
                    code, 0x01 if profile in _DVD else 0x00, bytes([first, 0, 0, 0])
                )
        features += _feature(
            0x0040, 0x09 if profile in (0x40, 0x41, 0x42, 0x43) else 0x08, bytes(28)
        )
        if self.burner:
            features += _feature(0x0041, 0x05 if profile in (0x41, 0x42, 0x43) else 0x04, bytes(20))
        features += _feature(0x0107, 0x15, bytes([0x1F, 0, 0, 0]))
        body = bytes([0, 0, profile >> 8, profile & 0xFF]) + features
        return len(body).to_bytes(4, "big") + body

    # ------------------------------------------------------------------ the disc
    def _disc_information(self, cdb: bytes, data: bytes) -> bytes:
        if self.profile in _DVD_OVERWRITTEN:
            answer = bytearray(34)
            answer[0:2] = (32).to_bytes(2, "big")
            done = self.formatted or self.profile == PROFILE_DVD_RW_OVERWRITE
            answer[2] = 0x10 | (2 | (3 << 2) if done else 0)  # erasable
            answer[3] = answer[4] = answer[5] = answer[6] = 1
            if self.profile == PROFILE_DVD_PLUS_RW and self.formatted:
                answer[7] = self.background_format
            return bytes(answer)
        if self.profile == PROFILE_BD_RE:
            answer = bytearray(34)
            answer[0:2] = (32).to_bytes(2, "big")
            answer[2] = 0x10 | (2 | (3 << 2) if self.formatted else 0)  # erasable
            answer[3] = answer[4] = answer[5] = answer[6] = 1
            return bytes(answer)
        if self.finalized:
            status, session = 2, 3
        elif self.closed_sessions or self.next_writable:
            # a session that holds data and is not closed is "incomplete", as the real drive says
            current = self.closed_sessions + 1
            begun = any(track.session == current and track.written for track in self.tracks)
            status, session = 1, 1 if begun else 0
        else:
            status, session = 0, 0
        sessions = self.closed_sessions + (0 if self.finalized else 1)
        last = len(self.tracks) if not self.finalized else self._last_closed_track()
        last += self.invisible_start is not None
        first = min(
            (n for n, track in enumerate(self.tracks, 1) if track.session == sessions),
            default=last,
        )
        answer = bytearray(34)
        answer[0:2] = (32).to_bytes(2, "big")
        answer[2] = status | (session << 2)
        answer[3] = 1
        answer[4], answer[9] = sessions & 0xFF, sessions >> 8
        answer[5], answer[10] = first & 0xFF, first >> 8
        answer[6], answer[11] = last & 0xFF, last >> 8
        answer[7] = 0x00 if self.profile in _DVD else 0x20
        if self.profile in _DVD:
            answer[2] |= 0x10 if self.profile == PROFILE_DVD_RW_SEQUENTIAL else 0x00
            if self.calibrated:
                answer[0:2] = (40).to_bytes(2, "big")
                answer[33] = 1
        return bytes(answer)

    def _last_closed_track(self) -> int:
        closed = [n for n, track in enumerate(self.tracks, 1) if track.closed]
        return closed[-1] if closed else 1

    def _track_information(self, cdb: bytes, data: bytes) -> bytes:
        number = int.from_bytes(cdb[2:6], "big")
        visible = len(self.tracks) if not self.finalized else self._last_closed_track()
        invisible = self.invisible_start
        if cdb[1] & 0x03 != 0x01 or not 1 <= number <= visible + (invisible is not None):
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        if self.profile in _DVD_OVERWRITTEN:
            answer = bytearray(36)
            answer[0:2] = (38).to_bytes(2, "big")
            answer[2] = answer[3] = 1
            answer[24:28] = self.formatted_blocks.to_bytes(4, "big")
            return bytes(answer)
        # the invisible track of a reserved DVD: blank, after the reserved area
        hidden = number > visible
        track = _Track(start=invisible or 0) if hidden else self.tracks[number - 1]
        answer = bytearray(36)
        answer[0:2] = (38).to_bytes(2, "big")
        answer[2], answer[32] = number & 0xFF, number >> 8
        answer[3], answer[33] = track.session & 0xFF, track.session >> 8
        answer[5] = 0x04
        answer[8:12] = track.start.to_bytes(4, "big")
        answer[20:24] = _CLUSTER.to_bytes(4, "big")
        if track.closed:
            answer[6] = 0x01
            answer[7] = 0x02  # the last recorded address is valid
            answer[24:28] = track.written.to_bytes(4, "big")
            answer[28:32] = max(0, track.start + track.written - 1).to_bytes(4, "big")
        else:
            room = self.capacity
            if self.reserved_blocks is not None and not hidden:
                room = self.reserved_blocks
                answer[6] |= 0x80
            free = room - track.start - track.written
            answer[6] |= 0x61 if track.written == 0 else 0x21
            answer[7] = 0x01  # the next writable address is valid
            answer[12:16] = (track.start + track.written).to_bytes(4, "big")
            answer[16:20] = free.to_bytes(4, "big")
            answer[24:28] = (room - track.start).to_bytes(4, "big")
        return bytes(answer)

    def _read_capacity(self, cdb: bytes, data: bytes) -> bytes:
        if self.profile == PROFILE_BD_RE or self.profile in _DVD_OVERWRITTEN:
            if not self.formatted:
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x30, 0x10)
            last = self.formatted_blocks - 1
        else:
            last = max(0, self.recorded - 1)
        return last.to_bytes(4, "big") + SECTOR.to_bytes(4, "big")

    def _format_capacities(self, cdb: bytes, data: bytes) -> bytes:
        if self.profile == PROFILE_DVD_PLUS_RW:
            current = _capacity_line(self.capacity, 0x02 if self.formatted else 0x01, SECTOR)
            lines = current + _capacity_line(self.capacity, 0x26 << 2, 0)
            return bytes([0, 0, 0, len(lines)]) + lines
        if self.profile in _DVD_RW:
            written = self.profile == PROFILE_DVD_RW_OVERWRITE or self.next_writable
            current = _capacity_line(self.capacity, 0x02 if written else 0x01, SECTOR)
            lines = current + _capacity_line(self.capacity, 0x00, _BLOCK)
            lines += _capacity_line(self.capacity, 0x15 << 2, _BLOCK)
            return bytes([0, 0, 0, len(lines)]) + lines
        if self.profile == PROFILE_BD_RE:
            if self.formatted:
                lines = _capacity_line(self.formatted_blocks, 0x02, SECTOR)
            else:
                lines = _capacity_line(self.capacity, 0x01, 20_480)
            lines += b"".join(
                _capacity_line(blocks, kind << 2, parameter)
                for kind, blocks, parameter in _BD_RE_FORMATS
            )
            return bytes([0, 0, 0, len(lines)]) + lines
        blank = not self.closed_sessions and not self.next_writable
        blocks = self.capacity if blank else self.recorded
        current = (
            blocks.to_bytes(4, "big") + bytes([0x01 if blank else 0x02]) + bytes([0x03, 0x10, 0])
        )
        return bytes([0, 0, 0, len(current)]) + current

    def _format_unit(self, cdb: bytes, data: bytes) -> bytes:
        if self.profile == PROFILE_DVD_PLUS_RW:
            return self._format_plus_rw(cdb, data)
        if self.profile != PROFILE_BD_RE:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x30, 0x06)
        if cdb[1] != 0x11 or len(data) != 12 or data[0:4] != bytes([0, 0x82, 0, 8]):
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x26)
        blocks = int.from_bytes(data[4:8], "big")
        kind, subtype = data[8] >> 2, data[8] & 0x03
        self.formats_asked.append((kind, subtype, blocks, int.from_bytes(data[9:12], "big")))
        offered = any((kind, blocks) == (line[0], line[1]) for line in _BD_RE_FORMATS)
        uncertified = kind == 0x30 and subtype in self.refused_certifications
        if kind in self.refused_formats or uncertified or not offered:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x26)
        self.formatted, self.formatted_blocks = True, blocks
        self.data.clear()  # what the disc held is lost
        self._formatting = self.format_polls
        return b""

    def _format_plus_rw(self, cdb: bytes, data: bytes) -> bytes:
        """FORMAT UNIT 26h: the format runs in the background."""
        if cdb[1] != 0x11 or len(data) != 12 or data[0:4] != bytes([0, 0x02, 0, 8]):
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x26)
        blocks = int.from_bytes(data[4:8], "big")
        restart = data[11] & 0x01
        if data[8] != 0x26 << 2 or blocks != self.capacity or (restart and not self.formatted):
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x26)
        self.formats_asked.append((0x26, restart, blocks, 0))
        if not self.formatted:
            self.data.clear()
        self.formatted, self.formatted_blocks, self.background_format = True, blocks, 2
        self._formatting = self.format_polls
        return b""

    def _blank(self, cdb: bytes, data: bytes) -> bytes:
        """BLANK of a DVD-RW: it becomes an empty sequential disc."""
        if self.profile not in _DVD_RW or cdb[1] & 0x07 not in (0, 1) or self.refuses_blank:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x30, 0x06)
        self.profile = PROFILE_DVD_RW_SEQUENTIAL
        self.data.clear()
        self.tracks = [_Track(start=0)]
        self.closed_sessions = 0
        self.finalized = False
        self.reserved_blocks = None
        self.blankings += 1
        self._formatting = self.format_polls
        return b""

    # ------------------------------------------------------------------ disc-at-once
    def _mode_sense(self, cdb: bytes, data: bytes) -> bytes:
        if cdb[2] & 0x3F != 0x05:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        # the page as a drive gives it: parameters that can be saved, a track of 16 sectors,
        # an audio pause of two seconds
        page = bytearray([0x85, 0x32, 0x41, 0x05, 0x08, 0x10] + [0] * 46)
        page[10:16] = bytes([0, 0, 0, 0x10, 0, 0x96])
        answer = bytearray((6 + len(page)).to_bytes(2, "big")) + bytes(6) + page
        return bytes(answer)

    def _mode_select(self, cdb: bytes, data: bytes) -> bytes:
        page = data[8:]
        if len(page) < 2 or page[0] != 0x05 or len(page) != 2 + page[1] or data[6:8] != bytes(2):
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x26)
        self.write_type, self.write_page = page[2] & 0x0F, page
        return b""

    def _send_opc(self, cdb: bytes, data: bytes) -> bytes:
        if self.calibration_error is not None:
            key, asc, ascq = self.calibration_error
            raise self._refuse(cdb, key, asc, ascq)
        self.calibrations += 1
        self.calibrated = True
        return b""

    def _reserve_track(self, cdb: bytes, data: bytes) -> bytes:
        blocks = int.from_bytes(cdb[5:9], "big")
        blank = not self.finalized and not self.next_writable and self.reserved_blocks is None
        if self.profile not in _MINUS or self.write_type != 2 or not blank:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x2C)
        if not 0 < blocks <= self.capacity:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        self.reserved_blocks = blocks
        return b""

    def _disc_structure(self, cdb: bytes, data: bytes) -> bytes:
        if self.profile in _DVD:
            return self._dvd_structure(cdb, data)
        if cdb[1] & 0x0F != 0x01 or cdb[7] != 0x00:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        unit = bytearray(4096)
        maker, kind, revision = self.media_id
        unit[0:2] = b"DI"
        unit[2], unit[3] = 0x01, 0x28
        unit[8:11] = b"BDW" if self.profile == PROFILE_BD_RE else b"BDR"
        unit[100:106] = maker.encode("ascii")[:6].ljust(6, b"\0")
        unit[106:109] = kind.encode("ascii")[:3].ljust(3, b"\0")
        unit[111] = revision & 0xFF
        return (4098).to_bytes(2, "big") + bytes(2) + bytes(unit)

    def _dvd_structure(self, cdb: bytes, data: bytes) -> bytes:
        """Who made a recordable DVD: ADIP of the "plus" ones, lead-in of the "minus" ones."""
        maker, kind, revision = self.media_id
        name = maker.encode("ascii")
        plus = self.profile in _PLUS_R or self.profile == PROFILE_DVD_PLUS_RW
        if cdb[1] & 0x0F or cdb[7] != (0x11 if plus else 0x0E):
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        if plus:
            body = bytearray(256)
            body[19:27] = name[:8].ljust(8, b"\0")
            body[27:30] = kind.encode("ascii")[:3].ljust(3, b"\0")
            body[30] = revision & 0xFF
        else:
            body = bytearray(8 * 4)
            body[16], body[24] = 0x03, 0x04
            whole = name[:12].ljust(12, b"\0")
            body[17:23], body[25:31] = whole[:6], whole[6:]
        return (len(body) + 2).to_bytes(2, "big") + bytes(2) + bytes(body)

    # ------------------------------------------------------------------ speed
    def _performance(self, cdb: bytes, data: bytes) -> bytes:
        if cdb[10] != 0x03:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        descriptors = b"".join(
            bytes([(speed.rotation << 3) | (0x02 if speed.exact else 0), 0, 0, 0])
            + speed.end_lba.to_bytes(4, "big")
            + speed.read_kbps.to_bytes(4, "big")
            + speed.kbps.to_bytes(4, "big")
            for speed in self.speeds
        )
        return (len(descriptors) + 4).to_bytes(4, "big") + bytes(4) + descriptors

    def _set_streaming(self, cdb: bytes, data: bytes) -> bytes:
        if self.refuse_speed:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x26)
        if len(data) != 28 or int.from_bytes(cdb[9:11], "big") != 28:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x1A)
        if int.from_bytes(data[16:20], "big") == 0 or int.from_bytes(data[24:28], "big") == 0:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x26)
        self.speed = int.from_bytes(data[20:24], "big") * 1000 // int.from_bytes(data[24:28], "big")
        self.speeds_asked.append(self.speed)
        return b""

    # ------------------------------------------------------------------ writing
    def _write(self, cdb: bytes, data: bytes) -> bytes:
        lba, blocks = int.from_bytes(cdb[2:6], "big"), int.from_bytes(cdb[7:9], "big")
        if self.profile == PROFILE_BD_RE:
            return self._overwrite(cdb, lba, blocks, data)
        if self.profile in _DVD_OVERWRITTEN:
            return self._overwrite(cdb, lba, blocks, data)
        sequential = self.profile == PROFILE_BD_R or self.profile in _MINUS | _PLUS_R
        if not sequential or self.finalized or self.open_track.closed:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x30, 0x05)
        if self.profile in _MINUS:
            if self.write_type != 2:
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x64)
            if self.reserved_blocks is None:
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x2C)
            if lba + blocks > self.reserved_blocks:
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x21, 0x02)
        if self.profile in _DVD:
            self._whole_blocks(cdb, lba, blocks)
        if len(data) != blocks * SECTOR:
            raise TransportError("the data do not match the sectors of the command", code=87)
        if self.busy_writes > 0:
            self.busy_writes -= 1
            raise self._refuse(cdb, NOT_READY, 0x04, 0x08)
        if self.stalls_above is not None and self.current_speed > self.stalls_above:
            raise TransportError("the simulated drive did not answer in time", code=121)
        if lba != self.next_writable:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x21, 0x02)
        if lba + blocks > self.capacity:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x21)
        failing = self.fail_write_at
        if failing is not None and lba <= failing < lba + blocks:
            raise self._refuse(cdb, MEDIUM_ERROR, 0x0C)
        self._wait(len(data))
        self.data.extend(bytes(lba * SECTOR - len(self.data)))  # the gap after a closed track
        self.data.extend(data)
        self.open_track.written += blocks
        return b""

    def _overwrite(self, cdb: bytes, lba: int, blocks: int, data: bytes) -> bytes:
        """A write on a BD-RE: anywhere, in whole error-correction blocks."""
        if not self.formatted:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x30, 0x10)
        if len(data) != blocks * SECTOR:
            raise TransportError("the data do not match the sectors of the command", code=87)
        if self.busy_writes > 0:
            self.busy_writes -= 1
            raise self._refuse(cdb, NOT_READY, 0x04, 0x08)
        if self.stalls_above is not None and self.current_speed > self.stalls_above:
            raise TransportError("the simulated drive did not answer in time", code=121)
        if self.profile in _DVD:
            self._whole_blocks(cdb, lba, blocks)
        else:
            whole = self.max_transfer >= _CLUSTER * SECTOR  # an adapter that carries a block
            if whole and (lba % _CLUSTER or blocks % _CLUSTER):
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x21, 0x02)
        if lba + blocks > self.formatted_blocks:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x21)
        failing = self.fail_write_at
        if failing is not None and lba <= failing < lba + blocks:
            raise self._refuse(cdb, MEDIUM_ERROR, 0x0C)
        self._wait(len(data))
        self.data.extend(bytes(max(0, lba * SECTOR - len(self.data))))
        self.data[lba * SECTOR : (lba + blocks) * SECTOR] = data
        return b""

    def _whole_blocks(self, cdb: bytes, lba: int, blocks: int) -> None:
        """A DVD is written by whole blocks of 16 sectors."""
        if self.max_transfer >= _BLOCK * SECTOR and (lba % _BLOCK or blocks % _BLOCK):
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x21, 0x02)

    def _synchronize(self, cdb: bytes, data: bytes) -> bytes:
        self._settling = self.settle_polls
        # a disc-at-once is closed as soon as its buffer is flushed, finished or not
        track = self.open_track
        at_once = self.profile in _MINUS and self.reserved_blocks is not None
        if at_once and track.written and not self.finalized:
            self.closed_short = track.written < (self.reserved_blocks or 0)
            self._close_track()
            self.closed_sessions = 1
            self.finalized = True
            self._stale = self.stale_until_reload
        return b""

    def _close(self, cdb: bytes, data: bytes) -> bytes:
        function, number = cdb[2] & 0x07, int.from_bytes(cdb[4:6], "big")
        if self.profile == PROFILE_BD_RE:  # nothing to close on it
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x2C)
        if function in self.refused_closes:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        if self.profile == PROFILE_DVD_PLUS_RW:
            if function not in (0b000, 0b010):
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
            if self.background_format == 2:
                done = len(self.data) >= self.formatted_blocks * SECTOR
                self.background_format = 3 if done else 1
            self._settling = self.settle_polls
            return b""
        if self.profile in _MINUS:  # nothing to close of a disc-at-once
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x2C)
        if self.finalized:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x2C)
        if function == 0b001:
            if number != len(self.tracks) or self.open_track.written == 0:
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
            self._close_track()
        elif function in (0b010, 0b110) or (function == 0b101 and self.profile in _PLUS_R):
            forgets = self.forgets_closing_above
            if forgets is not None and self.current_speed > forgets:
                self._settling = self.settle_polls
                return b""
            if self.open_track.written:
                self._close_track()
            session = self.closed_sessions + 1
            if not any(track.session == session and track.closed for track in self.tracks):
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x2C, 0x04)  # an empty session
            self.closed_sessions = session
            self.open_track.session = session + 1
            self._stale = self.stale_until_reload
            if function in (0b101, 0b110):
                self.finalized = True
        else:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        self._settling = self.settle_polls
        return b""

    def _close_track(self) -> None:
        """The open track gets its end, and a blank one starts on the next block."""
        track = self.open_track
        track.closed = True
        end = track.start + track.written
        start = -(-end // _CLUSTER) * _CLUSTER
        self.tracks.append(_Track(start=start, session=track.session))

    # ------------------------------------------------------------------ reading
    def _read(self, cdb: bytes, data: bytes) -> bytes:
        lba, blocks = int.from_bytes(cdb[2:6], "big"), int.from_bytes(cdb[7:9], "big")
        if self._stale:  # what the real drive answered to everything about its closed disc
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x24)
        if self.profile == PROFILE_BD_RE or self.profile in _DVD_OVERWRITTEN:
            if not self.formatted:
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x30, 0x10)
            if lba + blocks > self.formatted_blocks or (
                self.blank_reads_fail and (lba + blocks) * SECTOR > len(self.data)
            ):
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x21)
        elif lba + blocks > self.readable:
            raise self._refuse(cdb, ILLEGAL_REQUEST, 0x21)
        failing = self.fail_read_at
        if failing is not None and lba <= failing < lba + blocks:
            raise self._refuse(cdb, MEDIUM_ERROR, 0x11)
        self._wait(blocks * SECTOR)
        answer = bytearray(self.data[lba * SECTOR : (lba + blocks) * SECTOR])
        answer.extend(bytes(blocks * SECTOR - len(answer)))
        altered = self.corrupt_sector
        if altered is not None and lba <= altered < lba + blocks:
            answer[(altered - lba) * SECTOR] ^= 0xFF
        return bytes(answer)

    # ------------------------------------------------------------------ the tray
    def _removal(self, cdb: bytes, data: bytes) -> bytes:
        self.locked = bool(cdb[4] & 0x01)
        return b""

    def _start_stop(self, cdb: bytes, data: bytes) -> bytes:
        action = cdb[4] & 0x03
        if action == 0x02:  # eject
            if self.locked:
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x53, 0x02)
            self.ejected = True
            self.ejections += 1
            self._open_polls = 0
            self._stale = False  # the disc is looked at anew when it comes back
        elif action == 0x03 and self.ejected:  # load
            if not self.motor_tray:
                raise self._refuse(cdb, ILLEGAL_REQUEST, 0x53)
            self.ejected = False
        return b""


def _feature(code: int, flags: int, data: bytes) -> bytes:
    return code.to_bytes(2, "big") + bytes([flags, len(data)]) + data


def _capacity_line(blocks: int, kind: int, parameter: int) -> bytes:
    """A line of READ FORMAT CAPACITIES, ``kind`` being its fifth byte."""
    return blocks.to_bytes(4, "big") + bytes([kind]) + parameter.to_bytes(3, "big")


_HANDLERS = {
    0x00: "_test_unit_ready",
    0x04: "_format_unit",
    0x12: "_inquiry",
    0x1B: "_start_stop",
    0x1E: "_removal",
    0x23: "_format_capacities",
    0x25: "_read_capacity",
    0x28: "_read",
    0x2A: "_write",
    0x35: "_synchronize",
    0x46: "_configuration",
    0x51: "_disc_information",
    0x52: "_track_information",
    0x53: "_reserve_track",
    0x54: "_send_opc",
    0x55: "_mode_select",
    0x5A: "_mode_sense",
    0x5B: "_close",
    0xA1: "_blank",
    0xAC: "_performance",
    0xAD: "_disc_structure",
    0xB6: "_set_streaming",
}
#: Commands that a drive answers whatever its state (no unit attention, no "not ready").
_ALWAYS_ANSWERED = frozenset({0x12})
#: Commands that need no disc.
_WITHOUT_DISC = frozenset({0x12, 0x46, 0x1B, 0x1E, 0xAC, 0xB6})
SimulatedDrive._handlers = _HANDLERS
