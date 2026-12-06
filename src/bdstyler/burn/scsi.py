"""SCSI commands for an optical drive: what carries them, how a drive answers, what fails.

A drive is driven by command blocks (CDB) of 6, 10 or 12 bytes, each with at most one block of
data going to the drive or coming from it. The operating system carries them: SCSI pass-through
on Windows (:mod:`.windows`), ``SG_IO`` on Linux (:mod:`.linux`); the tests carry them to a drive
that exists in memory only (:mod:`.simulator`). All of them are a :class:`Transport`.

A command that the drive refuses ends with the status CHECK CONDITION and *sense data*: three
numbers — sense key, additional sense code (ASC) and its qualifier (ASCQ) — that say why
(:class:`Sense`). ``2 04 08`` is "long write in progress": come back later; ``3 0C 00`` is a
write error: the disc is lost. :class:`ScsiError` carries them; :class:`TransportError` is the
operating system refusing or losing the drive, before any answer of the drive.

No Qt import, nothing of the operating system here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

__all__ = [
    "DEFAULT_TIMEOUT",
    "SECTOR",
    "Buffer",
    "ScsiError",
    "Sense",
    "Transport",
    "TransportError",
    "command_name",
    "decode_sense",
]

#: Bytes of a sector of a data disc.
SECTOR = 2048
#: Seconds a command may take before the operating system gives it up.
DEFAULT_TIMEOUT = 30.0
#: Data that goes to the drive.
Buffer = bytes | bytearray | memoryview

#: Status of a command: only these two are answers of a healthy drive.
GOOD, CHECK_CONDITION, BUSY = 0x00, 0x02, 0x08

# Sense keys
NO_SENSE, RECOVERED_ERROR, NOT_READY, MEDIUM_ERROR = 0x0, 0x1, 0x2, 0x3
HARDWARE_ERROR, ILLEGAL_REQUEST, UNIT_ATTENTION, DATA_PROTECT = 0x4, 0x5, 0x6, 0x7
BLANK_CHECK, ABORTED_COMMAND = 0x8, 0xB

_KEYS = {
    0x0: "No sense",
    0x1: "Recovered error",
    0x2: "Not ready",
    0x3: "Medium error",
    0x4: "Hardware error",
    0x5: "Illegal request",
    0x6: "Unit attention",
    0x7: "Data protect",
    0x8: "Blank check",
    0x9: "Vendor specific",
    0xA: "Copy aborted",
    0xB: "Aborted command",
    0xD: "Volume overflow",
    0xE: "Miscompare",
}

#: What the codes that a burn can meet mean (SPC and MMC tables), for the journal: the standard
#: names, in English, are what one searches for.
_CODES: dict[tuple[int, int], str] = {
    (0x02, 0x00): "No seek complete",
    (0x04, 0x00): "Logical unit not ready, cause not reportable",
    (0x04, 0x01): "Logical unit is in process of becoming ready",
    (0x04, 0x02): "Logical unit not ready, initializing command required",
    (0x04, 0x03): "Logical unit not ready, manual intervention required",
    (0x04, 0x04): "Logical unit not ready, format in progress",
    (0x04, 0x07): "Logical unit not ready, operation in progress",
    (0x04, 0x08): "Logical unit not ready, long write in progress",
    (0x08, 0x00): "Logical unit communication failure",
    (0x09, 0x00): "Track following error",
    (0x09, 0x01): "Tracking servo failure",
    (0x09, 0x02): "Focus servo failure",
    (0x09, 0x03): "Spindle servo failure",
    (0x0C, 0x00): "Write error",
    (0x0C, 0x07): "Write error, recovery needed",
    (0x0C, 0x08): "Write error, recovery failed",
    (0x0C, 0x09): "Write error, loss of streaming",
    (0x0C, 0x0A): "Write error, padding blocks added",
    (0x0C, 0x0F): "Defects in error window",
    (0x11, 0x00): "Unrecovered read error",
    (0x11, 0x05): "L-EC uncorrectable error",
    (0x15, 0x00): "Random positioning error",
    (0x1A, 0x00): "Parameter list length error",
    (0x20, 0x00): "Invalid command operation code",
    (0x21, 0x00): "Logical block address out of range",
    (0x21, 0x02): "Invalid address for write",
    (0x21, 0x03): "Invalid write crossing layer jump",
    (0x24, 0x00): "Invalid field in CDB",
    (0x26, 0x00): "Invalid field in parameter list",
    (0x26, 0x01): "Parameter not supported",
    (0x26, 0x02): "Parameter value invalid",
    (0x27, 0x00): "Write protected",
    (0x28, 0x00): "Not ready to ready change, medium may have changed",
    (0x29, 0x00): "Power on, reset, or bus device reset occurred",
    (0x2A, 0x01): "Mode parameters changed",
    (0x2C, 0x00): "Command sequence error",
    (0x2C, 0x03): "Current program area is not empty",
    (0x2C, 0x04): "Current program area is empty",
    (0x2E, 0x00): "Insufficient time for operation",
    (0x30, 0x00): "Incompatible medium installed",
    (0x30, 0x01): "Cannot read medium, unknown format",
    (0x30, 0x02): "Cannot read medium, incompatible format",
    (0x30, 0x05): "Cannot write medium, incompatible format",
    (0x30, 0x06): "Cannot format medium, incompatible medium",
    (0x30, 0x09): "Current session not fixated for append",
    (0x30, 0x10): "Medium not formatted",
    (0x31, 0x00): "Medium format corrupted",
    (0x31, 0x01): "Format command failed",
    (0x3A, 0x00): "Medium not present",
    (0x3A, 0x01): "Medium not present, tray closed",
    (0x3A, 0x02): "Medium not present, tray open",
    (0x3E, 0x02): "Timeout on logical unit",
    (0x44, 0x00): "Internal target failure",
    (0x4E, 0x00): "Overlapped commands attempted",
    (0x51, 0x00): "Erase failure",
    (0x53, 0x00): "Media load or eject failed",
    (0x53, 0x02): "Medium removal prevented",
    (0x57, 0x00): "Unable to recover table of contents",
    (0x5A, 0x01): "Operator medium removal request",
    (0x63, 0x00): "End of user area encountered on this track",
    (0x63, 0x01): "Packet does not fit in available space",
    (0x64, 0x00): "Illegal mode for this track",
    (0x64, 0x01): "Invalid packet size",
    (0x72, 0x00): "Session fixation error",
    (0x72, 0x01): "Session fixation error writing lead-in",
    (0x72, 0x02): "Session fixation error writing lead-out",
    (0x72, 0x03): "Session fixation error, incomplete track in session",
    (0x72, 0x04): "Empty or partially written reserved track",
    (0x72, 0x05): "No more track reservations allowed",
    (0x73, 0x00): "CD control error",
    (0x73, 0x01): "Power calibration area almost full",
    (0x73, 0x02): "Power calibration area is full",
    (0x73, 0x03): "Power calibration area error",
    (0x73, 0x04): "Program memory area update failure",
    (0x73, 0x05): "Program memory area is full",
    (0x73, 0x06): "RMA/PMA is almost full",
    (0x73, 0x10): "Current power calibration area almost full",
    (0x73, 0x11): "Current power calibration area is full",
}

_COMMANDS = {
    0x00: "TEST UNIT READY",
    0x03: "REQUEST SENSE",
    0x04: "FORMAT UNIT",
    0x12: "INQUIRY",
    0x1B: "START STOP UNIT",
    0x1E: "PREVENT ALLOW MEDIUM REMOVAL",
    0x23: "READ FORMAT CAPACITIES",
    0x25: "READ CAPACITY",
    0x28: "READ(10)",
    0x2A: "WRITE(10)",
    0x35: "SYNCHRONIZE CACHE",
    0x46: "GET CONFIGURATION",
    0x4A: "GET EVENT STATUS NOTIFICATION",
    0x51: "READ DISC INFORMATION",
    0x52: "READ TRACK INFORMATION",
    0x53: "RESERVE TRACK",
    0x5A: "MODE SENSE(10)",
    0x5B: "CLOSE TRACK SESSION",
    0x5C: "READ BUFFER CAPACITY",
    0xA8: "READ(12)",
    0xAA: "WRITE(12)",
    0xAC: "GET PERFORMANCE",
    0xAD: "READ DISC STRUCTURE",
    0xB6: "SET STREAMING",
    0xBB: "SET CD SPEED",
}


def command_name(cdb: bytes) -> str:
    """The name of the command of ``cdb``, as the standards write it."""
    return _COMMANDS.get(cdb[0], f"command {cdb[0]:02X}h") if cdb else "no command"


@dataclass(frozen=True, slots=True)
class Sense:
    """Why a drive refused a command: sense key, additional sense code and its qualifier."""

    key: int
    asc: int
    ascq: int
    #: How far the operation that keeps the drive busy is (0 to 1), when the drive says it.
    progress: float | None = None

    @property
    def code(self) -> tuple[int, int, int]:
        return (self.key, self.asc, self.ascq)

    def is_(self, key: int, asc: int | None = None, ascq: int | None = None) -> bool:
        """Is it this key, and this code and qualifier when they are given?"""
        return (
            self.key == key
            and (asc is None or self.asc == asc)
            and (ascq is None or self.ascq == ascq)
        )

    @property
    def not_ready_yet(self) -> bool:
        """The drive is busy with something that ends by itself: asking again later works.

        Becoming ready, a format, an operation or a long write in progress.
        """
        return self.key == NOT_READY and self.asc == 0x04 and self.ascq in (0x01, 0x04, 0x07, 0x08)

    @property
    def no_medium(self) -> bool:
        return self.key == NOT_READY and self.asc == 0x3A

    def describe(self) -> str:
        """``[2 04 08] Logical unit not ready, long write in progress``."""
        name = _CODES.get((self.asc, self.ascq)) or _CODES.get((self.asc, 0x00))
        if name is None or (self.asc, self.ascq) == (0, 0):
            name = _KEYS.get(self.key, "Unknown sense key")
        return f"[{self.key:X} {self.asc:02X} {self.ascq:02X}] {name}"


def decode_sense(raw: bytes) -> Sense:
    """The sense data of a refused command, in its fixed (70h, 71h) or descriptor (72h, 73h) form.

    Data too short to say anything give ``Sense(0, 0, 0)``.
    """
    if len(raw) < 4:
        return Sense(0, 0, 0)
    form = raw[0] & 0x7F
    if form in (0x72, 0x73):
        progress: float | None = None
        end = min(len(raw), 8 + raw[7]) if len(raw) >= 8 else len(raw)
        position = 8
        while position + 2 <= end:  # descriptors: type, length, content
            kind, length = raw[position], raw[position + 1]
            if kind == 0x02 and position + 7 <= end and raw[position + 4] & 0x80:
                progress = int.from_bytes(raw[position + 5 : position + 7], "big") / 65536
            position += 2 + length
        return Sense(raw[1] & 0x0F, raw[2], raw[3], progress)
    if len(raw) < 14:
        return Sense(raw[2] & 0x0F, 0, 0)
    progress = None
    if len(raw) >= 18 and raw[15] & 0x80:  # sense-key specific bytes are valid: progress
        progress = int.from_bytes(raw[16:18], "big") / 65536
    return Sense(raw[2] & 0x0F, raw[12], raw[13], progress)


class ScsiError(Exception):
    """The drive refused a command (CHECK CONDITION), or was too busy to take it (BUSY)."""

    def __init__(self, cdb: bytes, sense: Sense, status: int = CHECK_CONDITION) -> None:
        self.cdb = bytes(cdb)
        self.sense = sense
        self.status = status
        what = "busy" if status == BUSY else sense.describe()
        if status not in (CHECK_CONDITION, BUSY):
            what = f"status {status:02X}h"
        super().__init__(f"{command_name(self.cdb)}: {what}")

    @property
    def busy(self) -> bool:
        return self.status == BUSY


class TransportError(Exception):
    """The operating system could not carry a command, or refused the drive.

    ``denied``: the user may not use the drive (rights); ``in_use``: another program holds it;
    ``code``: the error number of the system, when there is one.
    """

    def __init__(
        self, message: str, *, code: int | None = None, denied: bool = False, in_use: bool = False
    ) -> None:
        super().__init__(message)
        self.code = code
        self.denied = denied
        self.in_use = in_use


class Transport(Protocol):
    """Carries SCSI commands to one drive, one at a time."""

    #: Bytes of data that one command may carry.
    max_transfer: int

    def execute(
        self,
        cdb: bytes,
        *,
        data_in: int = 0,
        data_out: Buffer | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> bytes:
        """Runs the command ``cdb`` and returns the data that the drive sent.

        ``data_in``: bytes expected from the drive (the answer may be shorter); ``data_out``:
        data for the drive; never both. Raises :class:`ScsiError` when the drive refuses the
        command, :class:`TransportError` when it could not be carried.
        """
        ...

    def claim(self) -> None:
        """Keeps the other programs away from the drive, for a burn; raises
        :class:`TransportError` when one of them holds it."""
        ...

    def release(self) -> None:
        """Gives the drive back to the other programs; never raises."""
        ...

    def close(self) -> None:
        """Releases the drive and what the system gave to reach it; never raises."""
        ...
