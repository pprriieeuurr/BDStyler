"""Linux: SCSI commands carried to an optical drive by the ``SG_IO`` request of the kernel.

An optical drive is ``/dev/sr0`` (``sr1``…); ``/sys/block/sr*`` lists them and names them. The
device is opened for reading and writing without waiting for a disc (``O_NONBLOCK``: the kernel
then checks nothing of the disc, which is what a blank one needs), and each command goes
through ``ioctl(SG_IO)`` with an ``sg_io_hdr`` — what libburn and growisofs do.

For a burn, the device is opened again with ``O_EXCL`` (:meth:`LinuxTransport.claim`): the
kernel refuses it while a file system of the disc is mounted or while another program holds the
drive that way, and refuses them in turn for as long as BDStyler holds it. A desktop mounts a
disc that holds something as soon as it is put in (a BD-RE to burn again): BDStyler then
unmounts it (``udisksctl``), which fails while files of the disc are open. For the same time
the session is asked not to go to sleep (``systemd-inhibit``, when it is there), a request that
ends with the burn, and with BDStyler if it dies first.

The user must be allowed to write to the device: the desktops give this right to who sits at
the machine; elsewhere, it is the group of the device (``cdrom``, ``optical``).

Never tried on a drive: BDStyler's own trials were made on Windows. The structure is the one of
``<scsi/sg.h>``, and its layout is checked by the tests on every system; only what calls the
kernel needs Linux.
"""

from __future__ import annotations

import contextlib
import ctypes
import errno
import logging
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

from bdstyler.i18n import tr

from .job import Drive
from .scsi import (
    BUSY,
    CHECK_CONDITION,
    DEFAULT_TIMEOUT,
    GOOD,
    Buffer,
    ScsiError,
    Sense,
    TransportError,
    decode_sense,
)
from .system_tool import system_environment

__all__ = ["LinuxTransport", "drives", "open_drive"]

_LOG = logging.getLogger(__name__)

SG_IO = 0x2285
SG_DXFER_NONE, SG_DXFER_TO_DEV, SG_DXFER_FROM_DEV = -1, -2, -3
#: ``driver_status``: the sense data of the drive are there.
DRIVER_SENSE = 0x08
SENSE_SIZE = 64

#: What a command may carry when the kernel does not say.
_SAFE_TRANSFER = 64 * 1024
#: Seconds given to the program that keeps the session awake to end, then to obey.
_AWAKE_PATIENCE = 5.0
#: Seconds given to the unmounting of a disc.
_UNMOUNT_PATIENCE = 30.0
_SYS_BLOCK = Path("/sys/block")
#: ``host_status`` values that a burn can meet, for the journal.
_HOST_ERRORS = {
    0x01: "no connection to the drive",
    0x02: "bus busy",
    0x03: "command timed out",
    0x05: "command aborted",
    0x07: "internal error of the adapter",
    0x08: "the bus was reset",
}


class SgIoHdr(ctypes.Structure):
    """``struct sg_io_hdr``."""

    _fields_ = [
        ("interface_id", ctypes.c_int),
        ("dxfer_direction", ctypes.c_int),
        ("cmd_len", ctypes.c_ubyte),
        ("mx_sb_len", ctypes.c_ubyte),
        ("iovec_count", ctypes.c_ushort),
        ("dxfer_len", ctypes.c_uint),
        ("dxferp", ctypes.c_void_p),
        ("cmdp", ctypes.c_void_p),
        ("sbp", ctypes.c_void_p),
        ("timeout", ctypes.c_uint),
        ("flags", ctypes.c_uint),
        ("pack_id", ctypes.c_int),
        ("usr_ptr", ctypes.c_void_p),
        ("status", ctypes.c_ubyte),
        ("masked_status", ctypes.c_ubyte),
        ("msg_status", ctypes.c_ubyte),
        ("sb_len_wr", ctypes.c_ubyte),
        ("host_status", ctypes.c_ushort),
        ("driver_status", ctypes.c_ushort),
        ("resid", ctypes.c_int),
        ("duration", ctypes.c_uint),
        ("info", ctypes.c_uint),
    ]


def _ioctl(descriptor: int, request: int, header: SgIoHdr) -> None:
    """The request of the kernel; the header is changed in place."""
    if sys.platform != "win32":  # written this way for the type checker, which runs on Windows
        import fcntl

        fcntl.ioctl(descriptor, request, header)
    else:
        raise OSError("SG_IO exists on Linux only")


def _failure(path: str, error: OSError) -> TransportError:
    """The refusal of the system, with what to do about a right that is missing."""
    code = error.errno
    denied = code in (errno.EACCES, errno.EPERM)
    message = f"{path}: {error.strerror or error}"
    if denied:
        message = tr(
            "{message} (votre compte doit avoir le droit d'écrire sur ce périphérique : c'est "
            "souvent le groupe « cdrom »)"
        ).format(message=message)
    return TransportError(message, code=code, denied=denied, in_use=code == errno.EBUSY)


def _open(path: str, *, exclusive: bool) -> int:
    flags = os.O_RDWR | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
    if exclusive:
        flags |= os.O_EXCL
    try:
        return os.open(path, flags)
    except OSError as exc:
        raise _failure(path, exc) from exc


def _close(descriptor: int) -> None:
    os.close(descriptor)


def _run(command: list[str]) -> int:
    """Runs a program of the system to its end; its exit code."""
    done = subprocess.run(
        command,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=_UNMOUNT_PATIENCE,
        env=system_environment(),  # a program of the system: not the libraries of BDStyler
        check=False,
    )
    return done.returncode


def _unmount(path: str) -> bool:
    """Unmounts the file system of the disc in ``path``; ``False``: it stays, or was not there.

    ``udisksctl`` unmounts without a password what the desktop mounted for who sits at the
    machine; ``--no-user-interaction``: never a question that nobody would see.
    """
    program = shutil.which("udisksctl")
    if program is None:
        return False
    try:
        code = _run([program, "unmount", "--no-user-interaction", "-b", path])
    except (OSError, subprocess.SubprocessError) as exc:
        _LOG.info("the disc of %s could not be unmounted: %s", path, exc)
        return False
    _LOG.info("udisksctl unmount of %s: exit code %d", path, code)
    return code == 0


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return ""


def _max_transfer(path: str, root: Path = _SYS_BLOCK) -> int:
    """Bytes that one command may carry, as the queue of the device says it."""
    text = _text(root / Path(path).name / "queue" / "max_sectors_kb")
    try:
        size = int(text) * 1024
    except ValueError:
        return _SAFE_TRANSFER
    return size if size >= 2048 else _SAFE_TRANSFER


def drives(root: Path = _SYS_BLOCK) -> list[Drive]:
    """The optical drives of the machine."""
    found: list[Drive] = []
    try:
        entries = sorted(root.glob("sr[0-9]*"), key=lambda entry: (len(entry.name), entry.name))
    except OSError:
        return found
    for entry in entries:
        device = f"/dev/{entry.name}"
        words = (_text(entry / "device" / "vendor"), _text(entry / "device" / "model"))
        found.append(
            Drive(address=device, name=" ".join(word for word in words if word), location=device)
        )
    return found


def open_drive(drive: Drive) -> LinuxTransport:
    """What carries commands to ``drive``; raises :class:`~.scsi.TransportError`."""
    return LinuxTransport(drive.address)


class LinuxTransport:
    """An optical drive of Linux, opened to take SCSI commands."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._descriptor: int | None = _open(path, exclusive=False)
        self._exclusive = False
        self._awake: subprocess.Popen[bytes] | None = None
        self.max_transfer = _max_transfer(path)

    def execute(
        self,
        cdb: bytes,
        *,
        data_in: int = 0,
        data_out: Buffer | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> bytes:
        if self._descriptor is None:
            raise TransportError(f"{self.path}: the drive is closed")
        if data_in and data_out is not None:
            raise ValueError("a command carries data one way only")
        if not 6 <= len(cdb) <= 16:
            raise ValueError("a command block has 6 to 16 bytes")
        command = (ctypes.c_ubyte * len(cdb)).from_buffer_copy(cdb)
        sense = (ctypes.c_ubyte * SENSE_SIZE)()
        header = SgIoHdr()
        header.interface_id = ord("S")
        header.cmd_len = len(cdb)
        header.mx_sb_len = SENSE_SIZE
        header.cmdp = ctypes.addressof(command)
        header.sbp = ctypes.addressof(sense)
        header.timeout = max(1, math.ceil(timeout)) * 1000
        data: ctypes.Array[ctypes.c_ubyte] | None = None
        if data_out is not None and len(data_out):
            data = (ctypes.c_ubyte * len(data_out)).from_buffer_copy(bytes(data_out))
            header.dxfer_direction = SG_DXFER_TO_DEV
        elif data_in:
            data = (ctypes.c_ubyte * data_in)()
            header.dxfer_direction = SG_DXFER_FROM_DEV
        else:
            header.dxfer_direction = SG_DXFER_NONE
        if data is not None:
            header.dxfer_len = len(data)
            header.dxferp = ctypes.addressof(data)
        try:
            _ioctl(self._descriptor, SG_IO, header)
        except OSError as exc:
            raise _failure(self.path, exc) from exc
        return _answer(self.path, cdb, header, bytes(sense), data, data_in)

    def claim(self) -> None:
        if self._exclusive:
            return
        try:
            held = _open(self.path, exclusive=True)
        except TransportError as refused:
            if not refused.in_use or not _unmount(self.path):
                raise
            held = _open(self.path, exclusive=True)
        if self._descriptor is not None:
            _close(self._descriptor)
        self._descriptor, self._exclusive = held, True
        self._awake = _keep_awake()

    def release(self) -> None:
        awake, self._awake = self._awake, None
        if awake is not None:
            _let_sleep(awake)
        if not self._exclusive:
            return
        self._exclusive = False
        if self._descriptor is not None:
            _close(self._descriptor)
            self._descriptor = None
        with contextlib.suppress(TransportError):
            self._descriptor = _open(self.path, exclusive=False)

    def close(self) -> None:
        self.release()
        if self._descriptor is not None:
            _close(self._descriptor)
            self._descriptor = None

    def __del__(self) -> None:  # a transport forgotten open does not keep the drive
        with contextlib.suppress(Exception):
            self.close()


def _answer(
    path: str,
    cdb: bytes,
    header: SgIoHdr,
    sense: bytes,
    data: ctypes.Array[ctypes.c_ubyte] | None,
    data_in: int,
) -> bytes:
    """What the kernel filled in, as an answer or as the error it describes."""
    status = int(header.status)
    told = int(header.sb_len_wr)
    if told and (status == CHECK_CONDITION or int(header.driver_status) & DRIVER_SENSE):
        raise ScsiError(cdb, decode_sense(sense[:told]), CHECK_CONDITION)
    if status == BUSY:
        raise ScsiError(cdb, Sense(0, 0, 0), BUSY)
    host = int(header.host_status)
    if host:
        raise TransportError(f"{path}: {_HOST_ERRORS.get(host, f'host status {host:#04x}')}")
    if status != GOOD:
        raise ScsiError(cdb, decode_sense(sense[:told]), status)
    if not data_in or data is None:
        return b""
    return bytes(data[: max(0, data_in - max(0, int(header.resid)))])


def _keep_awake() -> subprocess.Popen[bytes] | None:
    """Asks the session not to go to sleep for as long as the returned program lives: a burn
    that a sleep interrupts is a lost disc. ``None``: nobody to ask.

    ``systemd-inhibit`` holds the request for as long as the program it starts runs. That
    program is ``cat``, which reads a pipe that BDStyler alone can write to: it ends when
    BDStyler closes the pipe (:func:`_let_sleep`), and by itself if BDStyler dies first — a
    machine is never kept awake by a burn that is over.
    """
    program = shutil.which("systemd-inhibit")
    if program is None:
        return None
    command = [
        program,
        "--what=sleep:idle",
        "--who=BDStyler",
        "--why=Burning a disc",
        "--mode=block",
        "cat",
    ]
    try:
        return subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=system_environment(),  # a program of the system: not the libraries of BDStyler
        )
    except OSError:
        return None


def _let_sleep(program: subprocess.Popen[bytes]) -> None:
    """Ends what :func:`_keep_awake` started: its pipe is closed, and a program that does not
    end by itself is told to."""
    with contextlib.suppress(OSError):
        if program.stdin is not None:
            program.stdin.close()
    try:
        program.wait(timeout=_AWAKE_PATIENCE)
    except (OSError, subprocess.SubprocessError):
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            program.terminate()
            program.wait(timeout=_AWAKE_PATIENCE)
