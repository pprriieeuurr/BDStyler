"""Windows: SCSI commands carried to an optical drive by the SCSI pass-through of the system.

A drive takes its commands through ``IOCTL_SCSI_PASS_THROUGH_DIRECT``, as every burning program
of Windows does; a user of the session may do it without being an administrator.

The drive is opened by its *device interface path* (``\\\\?\\usbstor#cdrom&…#{53f56308-…}``),
not by its letter. A letter opens the volume: the request goes through a file system — the "raw"
one for a blank disc —, and the driver of the drive (``cdrom.sys``) then knows nothing of the
handle and refuses to lock the drive for it. The interface path reaches the drive itself. It is
what the burning engine of Windows (IMAPI) opens too.

For a burn, the drive is taken away from the rest of the system
(:meth:`WindowsTransport.claim`), in two steps:

* the volume of its letter is locked and dismounted, and stays so: no file system reads a disc
  that is changing, and no program opens the letter;
* the drive is locked for this handle alone (``IOCTL_CDROM_EXCLUSIVE_ACCESS``): the commands of
  any other handle get "access denied", and the Explorer is told that the drive is taken.

Windows drops both locks by itself when the handles close: a BDStyler that dies leaves no drive
locked. For the same time, the machine is asked not to go to sleep: a burn that a sleep
interrupts is a lost disc.

The data of a command lie in memory that the system aligned on a page (``VirtualAlloc``): the
pass-through refuses a buffer that the adapter of the drive finds misaligned.

The structures are those of ``ntddscsi.h``, ``ntddcdrm.h`` and ``ntddstor.h``, in fixed-size
fields: their layout is checked by the tests on every system. Only what calls the system needs
Windows.
"""

from __future__ import annotations

import contextlib
import ctypes
import math
import sys
import time
import uuid
from functools import cache
from typing import Any

from .job import Drive
from .mmc import Mmc
from .scsi import (
    CHECK_CONDITION,
    DEFAULT_TIMEOUT,
    GOOD,
    Buffer,
    ScsiError,
    TransportError,
    decode_sense,
)

__all__ = ["WindowsTransport", "drives", "open_drive", "optical_drives"]

GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
FILE_SHARE_READ, FILE_SHARE_WRITE = 0x1, 0x2
OPEN_EXISTING = 3
DRIVE_CDROM = 5
MEM_COMMIT, MEM_RESERVE, MEM_RELEASE = 0x1000, 0x2000, 0x8000
PAGE_READWRITE = 0x04

IOCTL_SCSI_PASS_THROUGH_DIRECT = 0x0004D014
IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
IOCTL_STORAGE_GET_DEVICE_NUMBER = 0x002D1080
IOCTL_CDROM_EXCLUSIVE_ACCESS = 0x0002C05C
FSCTL_LOCK_VOLUME, FSCTL_UNLOCK_VOLUME, FSCTL_DISMOUNT_VOLUME = 0x00090018, 0x0009001C, 0x00090020

SCSI_IOCTL_DATA_OUT, SCSI_IOCTL_DATA_IN, SCSI_IOCTL_DATA_UNSPECIFIED = 0, 1, 2
SENSE_SIZE = 32

EXCLUSIVE_QUERY, EXCLUSIVE_LOCK, EXCLUSIVE_UNLOCK = 0, 1, 2
CDROM_LOCK_IGNORE_VOLUME = 0x1
#: Who holds the drive, as Windows tells the other programs (letters, digits, spaces only).
CALLER_NAME = b"BDStyler"
#: The class of the device interfaces of the optical drives (``GUID_DEVINTERFACE_CDROM``).
CDROM_INTERFACE = uuid.UUID("{53F56308-B6BF-11D0-94F2-00A0C91EFB8B}")

ERROR_INVALID_FUNCTION, ERROR_ACCESS_DENIED, ERROR_NOT_SUPPORTED = 1, 5, 50
ERROR_SHARING_VIOLATION, ERROR_LOCK_VIOLATION, ERROR_DRIVE_LOCKED, ERROR_BUSY = 32, 33, 108, 170
_IN_USE = (ERROR_SHARING_VIOLATION, ERROR_LOCK_VIOLATION, ERROR_BUSY, ERROR_DRIVE_LOCKED)
CR_SUCCESS, CR_BUFFER_SMALL = 0x00, 0x1A

#: ``SetThreadExecutionState``: the machine does not go to sleep while this thread asks so.
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001

#: Bytes of the aligned buffer at first; it grows with the largest command.
_BUFFER = 64 * 1024
#: What a command may carry when the adapter does not say: every adapter takes this much.
_SAFE_TRANSFER = 64 * 1024
#: Tries, and seconds between them, to lock a volume that the system is still looking at.
_LOCK_TRIES, _LOCK_PAUSE = 20, 0.25


class ScsiPassThroughDirect(ctypes.Structure):
    """``SCSI_PASS_THROUGH_DIRECT``."""

    _fields_ = [
        ("Length", ctypes.c_uint16),
        ("ScsiStatus", ctypes.c_uint8),
        ("PathId", ctypes.c_uint8),
        ("TargetId", ctypes.c_uint8),
        ("Lun", ctypes.c_uint8),
        ("CdbLength", ctypes.c_uint8),
        ("SenseInfoLength", ctypes.c_uint8),
        ("DataIn", ctypes.c_uint8),
        ("DataTransferLength", ctypes.c_uint32),
        ("TimeOutValue", ctypes.c_uint32),
        ("DataBuffer", ctypes.c_void_p),
        ("SenseInfoOffset", ctypes.c_uint32),
        ("Cdb", ctypes.c_uint8 * 16),
    ]


class PassThroughRequest(ctypes.Structure):
    """The command and, after it, the room for the sense data of the drive."""

    _fields_ = [
        ("sptd", ScsiPassThroughDirect),
        ("filler", ctypes.c_uint32),
        ("sense", ctypes.c_uint8 * SENSE_SIZE),
    ]


class CdromExclusiveAccess(ctypes.Structure):
    """``CDROM_EXCLUSIVE_ACCESS``: a query or an unlock."""

    _fields_ = [("RequestType", ctypes.c_int32), ("Flags", ctypes.c_uint32)]


class CdromExclusiveLock(ctypes.Structure):
    """``CDROM_EXCLUSIVE_LOCK``: a lock, with the name of who asks."""

    _fields_ = [("Access", CdromExclusiveAccess), ("CallerName", ctypes.c_uint8 * 64)]


class CdromExclusiveLockState(ctypes.Structure):
    """``CDROM_EXCLUSIVE_LOCK_STATE``: who holds the drive, if anyone."""

    _fields_ = [("LockState", ctypes.c_uint8), ("CallerName", ctypes.c_uint8 * 64)]


class StoragePropertyQuery(ctypes.Structure):
    """``STORAGE_PROPERTY_QUERY``."""

    _fields_ = [
        ("PropertyId", ctypes.c_uint32),
        ("QueryType", ctypes.c_uint32),
        ("AdditionalParameters", ctypes.c_uint8 * 4),
    ]


class StorageAdapterDescriptor(ctypes.Structure):
    """The head of ``STORAGE_ADAPTER_DESCRIPTOR``: what a command may carry."""

    _fields_ = [
        ("Version", ctypes.c_uint32),
        ("Size", ctypes.c_uint32),
        ("MaximumTransferLength", ctypes.c_uint32),
        ("MaximumPhysicalPages", ctypes.c_uint32),
        ("AlignmentMask", ctypes.c_uint32),
    ]


class StorageDeviceNumber(ctypes.Structure):
    """``STORAGE_DEVICE_NUMBER``: the same for a drive and for the volume of its letter."""

    _fields_ = [
        ("DeviceType", ctypes.c_uint32),
        ("DeviceNumber", ctypes.c_uint32),
        ("PartitionNumber", ctypes.c_uint32),
    ]


@cache
def _kernel32() -> Any:
    """The functions of the system used here, with their types (pointers are 64 bits wide)."""
    if sys.platform != "win32":
        raise OSError("the SCSI pass-through of Windows exists on Windows only")
    library = ctypes.WinDLL("kernel32", use_last_error=True)
    pointer, dword = ctypes.c_void_p, ctypes.c_uint32
    library.CreateFileW.argtypes = [
        ctypes.c_wchar_p,
        dword,
        dword,
        pointer,
        dword,
        dword,
        pointer,
    ]
    library.CreateFileW.restype = pointer
    library.CloseHandle.argtypes = [pointer]
    library.CloseHandle.restype = ctypes.c_int
    library.DeviceIoControl.argtypes = [
        pointer,
        dword,
        pointer,
        dword,
        pointer,
        dword,
        ctypes.POINTER(dword),
        pointer,
    ]
    library.DeviceIoControl.restype = ctypes.c_int
    library.GetLogicalDrives.argtypes = []
    library.GetLogicalDrives.restype = dword
    library.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
    library.GetDriveTypeW.restype = ctypes.c_uint
    library.VirtualAlloc.argtypes = [pointer, ctypes.c_size_t, dword, dword]
    library.VirtualAlloc.restype = pointer
    library.VirtualFree.argtypes = [pointer, ctypes.c_size_t, dword]
    library.VirtualFree.restype = ctypes.c_int
    library.SetThreadExecutionState.argtypes = [dword]
    library.SetThreadExecutionState.restype = dword
    return library


@cache
def _cfgmgr32() -> Any:
    """The configuration manager: it lists the device interfaces."""
    if sys.platform != "win32":
        raise OSError("the configuration manager of Windows exists on Windows only")
    library = ctypes.WinDLL("cfgmgr32")
    pointer, ulong = ctypes.c_void_p, ctypes.c_uint32
    library.CM_Get_Device_Interface_List_SizeW.argtypes = [
        ctypes.POINTER(ulong),
        pointer,
        pointer,
        ulong,
    ]
    library.CM_Get_Device_Interface_List_SizeW.restype = ulong
    library.CM_Get_Device_Interface_ListW.argtypes = [pointer, pointer, pointer, ulong, ulong]
    library.CM_Get_Device_Interface_ListW.restype = ulong
    return library


def _last_error() -> int:
    """The error number that the last call of the system left."""
    return ctypes.get_last_error() if sys.platform == "win32" else 0


def _failure(what: str, code: int) -> TransportError:
    """The refusal of the system, in its own words."""
    text = ctypes.FormatError(code).strip() if sys.platform == "win32" else ""
    return TransportError(
        f"{what}: {text} (error {code})" if text else f"{what}: error {code}",
        code=code,
        denied=code == ERROR_ACCESS_DENIED,
        in_use=code in _IN_USE,
    )


class _Handle:
    """A device or a volume, opened; closed with :meth:`close`."""

    def __init__(self, path: str, access: int) -> None:
        self.path = path
        self._api = _kernel32()
        handle = self._api.CreateFileW(
            path, access, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING, 0, None
        )
        if handle is None or handle == ctypes.c_void_p(-1).value:
            raise _failure(_short(path), _last_error())
        self._handle: int | None = handle

    @property
    def open(self) -> bool:
        return self._handle is not None

    def control(
        self,
        code: int,
        request: ctypes.Structure | None = None,
        answer: ctypes.Structure | None = None,
    ) -> int:
        """A control request; returns 0, or the error number of the system when it refuses."""
        returned = ctypes.c_uint32(0)
        done = self._api.DeviceIoControl(
            self._handle,
            code,
            ctypes.byref(request) if request is not None else None,
            ctypes.sizeof(request) if request is not None else 0,
            ctypes.byref(answer) if answer is not None else None,
            ctypes.sizeof(answer) if answer is not None else 0,
            ctypes.byref(returned),
            None,
        )
        return 0 if done else (_last_error() or ERROR_INVALID_FUNCTION)

    def close(self) -> None:
        if self._handle is not None:
            self._api.CloseHandle(self._handle)
            self._handle = None


def _short(path: str) -> str:
    """A device interface path is three lines long: its drive is named by its second part."""
    parts = path.split("#")
    return parts[1] if path.startswith("\\\\?\\") and len(parts) > 2 else path


def _device_number(path: str) -> tuple[int, int] | None:
    """What Windows numbers a drive with, read without any right on it; ``None``: not told."""
    try:
        handle = _Handle(path, 0)
    except TransportError:
        return None
    try:
        number = StorageDeviceNumber()
        if handle.control(IOCTL_STORAGE_GET_DEVICE_NUMBER, None, number):
            return None
        return int(number.DeviceType), int(number.DeviceNumber)
    finally:
        handle.close()


def _interface_paths() -> list[str]:
    """The device interface paths of the optical drives that are present."""
    api = _cfgmgr32()
    guid = (ctypes.c_ubyte * 16).from_buffer_copy(CDROM_INTERFACE.bytes_le)
    for _attempt in range(4):  # the list may grow between its measure and its reading
        size = ctypes.c_uint32(0)
        if api.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), guid, None, 0) != CR_SUCCESS:
            return []
        if size.value <= 1:
            return []
        buffer = ctypes.create_unicode_buffer(size.value)
        code = api.CM_Get_Device_Interface_ListW(guid, None, buffer, size.value, 0)
        if code == CR_SUCCESS:
            listed = ctypes.wstring_at(buffer, size.value)
            return [path for path in listed.split("\0") if path]
        if code != CR_BUFFER_SMALL:
            return []
    return []


def _letters() -> dict[tuple[int, int], str]:
    """The letter of each optical drive that has one, by the number of the drive."""
    api = _kernel32()
    present = api.GetLogicalDrives()
    found: dict[tuple[int, int], str] = {}
    for index, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        if present & (1 << index) and api.GetDriveTypeW(f"{letter}:\\") == DRIVE_CDROM:
            number = _device_number(f"\\\\.\\{letter}:")
            if number is not None:
                found.setdefault(number, letter)
    return found


def optical_drives() -> list[tuple[str, str | None]]:
    """The optical drives of the machine, virtual ones included: what opens each
    (:class:`WindowsTransport`), and its letter ("D") when it has one."""
    letters = _letters()
    drives: list[tuple[str, str | None]] = []
    for path in _interface_paths():
        number = _device_number(path)
        drives.append((path, letters.get(number) if number is not None else None))
    return drives


def _name_from_path(path: str) -> str:
    """Who a drive is, as its device interface path spells it (``Ven_…&Prod_…``)."""
    words: list[str] = []
    for part in _short(path).split("&"):
        key, _, value = part.partition("_")
        if key.lower() in ("ven", "prod") and value:
            words.append(value.replace("_", " ").strip())
    return " ".join(word for word in words if word)


def _inquiry_name(path: str) -> str:
    """Who a drive says it is; empty when it cannot be asked (another program holds it)."""
    try:
        transport = WindowsTransport(path)
    except TransportError:
        return ""
    try:
        identity = Mmc(transport).inquiry()
    except (ScsiError, TransportError):
        return ""
    finally:
        transport.close()
    return f"{identity.vendor} {identity.product}".strip()


def drives() -> list[Drive]:
    """The optical drives of the machine."""
    return [
        Drive(
            address=path,
            name=_inquiry_name(path) or _name_from_path(path),
            location=f"{letter}:" if letter else "",
        )
        for path, letter in optical_drives()
    ]


def open_drive(drive: Drive) -> WindowsTransport:
    """What carries commands to ``drive``; raises :class:`~.scsi.TransportError`."""
    letter = drive.location[:1] if len(drive.location) == 2 and drive.location[1] == ":" else ""
    return WindowsTransport(drive.address, letter or None)


class WindowsTransport:
    """An optical drive of Windows, opened to take SCSI commands.

    ``path``: its device interface path; ``letter``: its letter, for the volume to lock
    during a burn.
    """

    def __init__(self, path: str, letter: str | None = None) -> None:
        self.path = path
        self.letter = letter
        self._api = _kernel32()
        self._address: int | None = None
        self._size = 0
        self._claimed = False
        self._volume: _Handle | None = None
        self._device = _Handle(path, GENERIC_READ | GENERIC_WRITE)
        try:
            self._reserve(_BUFFER)
            self.max_transfer = self._adapter_limit()
        except BaseException:
            self.close()
            raise

    # ------------------------------------------------------------------ memory
    def _reserve(self, size: int) -> int:
        """An aligned buffer of at least ``size`` bytes; returns its address."""
        held = self._address
        if held is not None and size <= self._size:
            return held
        self._free()
        address = self._api.VirtualAlloc(None, size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
        if not address:
            raise _failure("VirtualAlloc", _last_error())
        self._address, self._size = int(address), size
        return int(address)

    def _free(self) -> None:
        if self._address is not None:
            self._api.VirtualFree(self._address, 0, MEM_RELEASE)
            self._address, self._size = None, 0

    def _adapter_limit(self) -> int:
        """Bytes that one command may carry through the adapter of the drive (USB, SATA…)."""
        query = StoragePropertyQuery(PropertyId=1, QueryType=0)  # adapter property, standard
        answer = StorageAdapterDescriptor()
        if self._device.control(IOCTL_STORAGE_QUERY_PROPERTY, query, answer):
            return _SAFE_TRANSFER
        limit = int(answer.MaximumTransferLength)
        pages = int(answer.MaximumPhysicalPages)
        if pages > 1:  # a buffer that starts on a page fills one page less than counted
            limit = min(limit, (pages - 1) * 4096) if limit else (pages - 1) * 4096
        return limit if limit >= 2048 else _SAFE_TRANSFER

    # ------------------------------------------------------------------ commands
    def execute(
        self,
        cdb: bytes,
        *,
        data_in: int = 0,
        data_out: Buffer | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> bytes:
        if not self._device.open:
            raise TransportError(f"{_short(self.path)}: the drive is closed")
        if data_in and data_out is not None:
            raise ValueError("a command carries data one way only")
        if not 6 <= len(cdb) <= 16:
            raise ValueError("a command block has 6 to 16 bytes")
        size = data_in or (len(data_out) if data_out is not None else 0)
        buffer = self._reserve(size)
        request = PassThroughRequest()
        block = request.sptd
        block.Length = ctypes.sizeof(ScsiPassThroughDirect)
        block.CdbLength = len(cdb)
        block.SenseInfoLength = SENSE_SIZE
        block.SenseInfoOffset = PassThroughRequest.sense.offset
        block.DataTransferLength = size
        block.TimeOutValue = max(1, math.ceil(timeout))
        ctypes.memmove(block.Cdb, cdb, len(cdb))
        if size == 0:
            block.DataIn = SCSI_IOCTL_DATA_UNSPECIFIED
        elif data_out is not None:
            block.DataIn = SCSI_IOCTL_DATA_OUT
            block.DataBuffer = buffer
            source = data_out if isinstance(data_out, bytes) else bytes(data_out)
            ctypes.memmove(buffer, source, size)
        else:
            block.DataIn = SCSI_IOCTL_DATA_IN
            block.DataBuffer = buffer
        code = self._device.control(IOCTL_SCSI_PASS_THROUGH_DIRECT, request, request)
        if code:
            raise _failure(_short(self.path), code)
        status = int(block.ScsiStatus)
        if status == GOOD:
            if not data_in:
                return b""
            return ctypes.string_at(buffer, min(int(block.DataTransferLength), size))
        sense = bytes(request.sense) if status == CHECK_CONDITION else b""
        raise ScsiError(cdb, decode_sense(sense), status)

    # ------------------------------------------------------------------ exclusive use
    def exclusive_holder(self) -> str | None:
        """The program that holds the drive for itself, as it named itself; ``None``: nobody."""
        query = CdromExclusiveAccess(RequestType=EXCLUSIVE_QUERY, Flags=0)
        state = CdromExclusiveLockState()
        if self._device.control(IOCTL_CDROM_EXCLUSIVE_ACCESS, query, state) or not state.LockState:
            return None
        return bytes(state.CallerName).split(b"\0", 1)[0].decode("ascii", "replace") or "?"

    def claim(self) -> None:
        if self._claimed:
            return
        self._lock_volume()
        lock = CdromExclusiveLock()
        lock.Access.RequestType = EXCLUSIVE_LOCK
        # the volume is dealt with above: the driver need not look at it again
        lock.Access.Flags = CDROM_LOCK_IGNORE_VOLUME
        ctypes.memmove(lock.CallerName, CALLER_NAME, len(CALLER_NAME))
        code = self._device.control(IOCTL_CDROM_EXCLUSIVE_ACCESS, lock)
        if code in (ERROR_INVALID_FUNCTION, ERROR_NOT_SUPPORTED) and self._volume is not None:
            code = 0  # a drive whose driver has no such lock: the locked volume is what there is
        elif code:
            holder = self.exclusive_holder()
            self._unlock_volume()
            if holder is not None:
                raise TransportError(
                    f"{_short(self.path)}: held by {holder}", code=code, in_use=True
                )
            raise _failure(_short(self.path), code)
        self._claimed = True
        self._api.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)

    def _lock_volume(self) -> None:
        """Locks and dismounts the volume of the letter, and keeps it so."""
        if self.letter is None or self._volume is not None:
            return
        try:
            volume = _Handle(f"\\\\.\\{self.letter}:", GENERIC_READ | GENERIC_WRITE)
        except TransportError as exc:
            raise TransportError(str(exc), code=exc.code, in_use=True) from exc
        code = 0
        for _attempt in range(_LOCK_TRIES):
            code = volume.control(FSCTL_LOCK_VOLUME)
            if code != ERROR_ACCESS_DENIED:
                break
            time.sleep(_LOCK_PAUSE)  # files of the disc are open, or the system looks at it
        if code == ERROR_ACCESS_DENIED:
            volume.close()
            raise _failure(f"{self.letter}:", ERROR_DRIVE_LOCKED)
        if code == 0:
            volume.control(FSCTL_DISMOUNT_VOLUME)
            self._volume = volume
        else:  # nothing there to lock: the lock of the drive is what there is
            volume.close()

    def _unlock_volume(self) -> None:
        if self._volume is not None:
            self._volume.control(FSCTL_UNLOCK_VOLUME)
            self._volume.close()
            self._volume = None

    def release(self) -> None:
        if self._claimed and self._device.open:
            unlock = CdromExclusiveAccess(RequestType=EXCLUSIVE_UNLOCK, Flags=0)
            self._device.control(IOCTL_CDROM_EXCLUSIVE_ACCESS, unlock)
        if self._claimed:
            self._api.SetThreadExecutionState(ES_CONTINUOUS)
        self._claimed = False
        self._unlock_volume()

    def close(self) -> None:
        if self._device.open:
            self.release()
            self._device.close()
        self._free()

    def __del__(self) -> None:  # a transport forgotten open does not keep the drive
        with contextlib.suppress(Exception):
            self.close()
