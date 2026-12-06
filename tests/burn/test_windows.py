"""The way to the drives of Windows (``bdstyler.burn.windows``): the structures and the codes
that Windows documents, and the transport on a pretend kernel that carries its commands to a
simulated drive — on every system, without a drive."""

from __future__ import annotations

import ctypes
from pathlib import Path

import pytest

from bdstyler.burn import engine, windows
from bdstyler.burn.job import BurnOptions, DiscState, Drive
from bdstyler.burn.mmc import Mmc
from bdstyler.burn.scsi import ScsiError, TransportError
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.burn.windows import WindowsTransport

INTERFACE = (
    "\\\\?\\USBSTOR#CdRom&Ven_HL-DT-ST&Prod_BD-RE_BU40N&Rev_1.04#0123456789&0"
    "#{53f56308-b6bf-11d0-94f2-00a0c91efb8b}"
)
INVALID_HANDLE = ctypes.c_void_p(-1).value


class Kernel:
    """The functions of Windows that the transport calls, on one simulated drive that has a
    letter. What the transport hands over (``byref`` of a structure) is read as Windows would
    read the memory behind it."""

    def __init__(self, drive: SimulatedDrive, letter: str = "E") -> None:
        self.drive = drive
        self.letter = letter
        self.last_error = 0
        self.handles: dict[int, str] = {}  # handle -> "device" or "volume"
        self.memory: dict[int, ctypes.Array[ctypes.c_char]] = {}
        self.holder: bytes | None = None  # who holds the drive for itself
        self.holder_handle: int | None = None
        self.volume_locked = False
        self.dismounted = False
        self.files_open = 0  # tries to lock the volume that find files of the disc open
        self.execution_states: list[int] = []
        self.max_transfer = 64 * 1024
        self.missing = False  # the drive was unplugged
        self._next = 100

    # ---- handles
    def CreateFileW(self, path: str, access: int, *others: object) -> int | None:
        kind = "volume" if path == f"\\\\.\\{self.letter}:" else "device"
        if self.missing or (kind == "device" and path != INTERFACE):
            self.last_error = 2
            return INVALID_HANDLE
        if kind == "device" and self.holder is not None and access:
            pass  # Windows opens it; the commands are refused
        self._next += 1
        self.handles[self._next] = kind
        return self._next

    def CloseHandle(self, handle: int) -> int:
        kind = self.handles.pop(handle)
        if kind == "volume":
            self.volume_locked = False  # the lock of a volume ends with its handle
        if handle == self.holder_handle:
            self.holder = self.holder_handle = None
        return 1

    # ---- memory
    def VirtualAlloc(self, address: object, size: int, kind: int, protection: int) -> int:
        block = ctypes.create_string_buffer(size)
        self.memory[ctypes.addressof(block)] = block
        return ctypes.addressof(block)

    def VirtualFree(self, address: int, size: int, kind: int) -> int:
        del self.memory[address]
        return 1

    # ---- the rest
    def GetLogicalDrives(self) -> int:
        return (1 << 2) | (1 << (ord(self.letter) - ord("A")))  # C: and the drive

    def GetDriveTypeW(self, root: str) -> int:
        return windows.DRIVE_CDROM if root == f"{self.letter}:\\" else 3

    def SetThreadExecutionState(self, state: int) -> int:
        self.execution_states.append(state)
        return 0

    def DeviceIoControl(
        self,
        handle: int,
        code: int,
        request: object,
        request_size: int,
        answer: object,
        answer_size: int,
        returned: object,
        overlapped: object,
    ) -> int:
        kind = self.handles[handle]
        sent = getattr(request, "_obj", None)
        received = getattr(answer, "_obj", None)
        self.last_error = 0
        if code == windows.IOCTL_STORAGE_GET_DEVICE_NUMBER:
            received.DeviceType, received.DeviceNumber = 2, 7  # the same for both handles
            return 1
        if kind == "volume":
            return self._volume(code)
        if code == windows.IOCTL_STORAGE_QUERY_PROPERTY:
            assert (sent.PropertyId, sent.QueryType) == (1, 0)
            received.MaximumTransferLength = self.max_transfer
            received.MaximumPhysicalPages = self.max_transfer // 4096 + 1
            return 1
        if code == windows.IOCTL_CDROM_EXCLUSIVE_ACCESS:
            return self._exclusive(handle, sent, received)
        if code == windows.IOCTL_SCSI_PASS_THROUGH_DIRECT:
            if self.holder is not None and handle != self.holder_handle:
                return self._fail(windows.ERROR_ACCESS_DENIED)
            return self._command(sent)
        return self._fail(windows.ERROR_INVALID_FUNCTION)

    def _fail(self, code: int) -> int:
        self.last_error = code
        return 0

    def _volume(self, code: int) -> int:
        if code == windows.FSCTL_LOCK_VOLUME:
            if self.files_open > 0:
                self.files_open -= 1
                return self._fail(windows.ERROR_ACCESS_DENIED)
            self.volume_locked = True
            return 1
        if code == windows.FSCTL_DISMOUNT_VOLUME:
            assert self.volume_locked
            self.dismounted = True
            return 1
        if code == windows.FSCTL_UNLOCK_VOLUME:
            self.volume_locked = False
            return 1
        return self._fail(windows.ERROR_INVALID_FUNCTION)

    def _exclusive(self, handle: int, sent: object, received: object) -> int:
        if isinstance(sent, windows.CdromExclusiveLock):
            assert sent.Access.RequestType == windows.EXCLUSIVE_LOCK
            assert sent.Access.Flags == windows.CDROM_LOCK_IGNORE_VOLUME
            if self.holder is not None:
                return self._fail(windows.ERROR_ACCESS_DENIED)
            self.holder = bytes(sent.CallerName).split(b"\0", 1)[0]
            self.holder_handle = handle
            return 1
        if sent.RequestType == windows.EXCLUSIVE_QUERY:
            received.LockState = 1 if self.holder is not None else 0
            name = self.holder or b""
            ctypes.memmove(received.CallerName, name, len(name))
            return 1
        assert sent.RequestType == windows.EXCLUSIVE_UNLOCK
        if handle == self.holder_handle:
            self.holder = self.holder_handle = None
        return 1

    def _command(self, request: object) -> int:
        block = request.sptd
        assert block.Length == ctypes.sizeof(windows.ScsiPassThroughDirect)
        assert block.SenseInfoOffset == windows.PassThroughRequest.sense.offset
        cdb = bytes(block.Cdb[: block.CdbLength])
        size = int(block.DataTransferLength)
        data_out = None
        if block.DataIn == windows.SCSI_IOCTL_DATA_OUT:
            assert block.DataBuffer in self.memory  # the aligned buffer, nothing else
            data_out = ctypes.string_at(block.DataBuffer, size)
        try:
            answer = self.drive.execute(
                cdb,
                data_in=size if block.DataIn == windows.SCSI_IOCTL_DATA_IN else 0,
                data_out=data_out,
                timeout=float(block.TimeOutValue),
            )
        except ScsiError as exc:
            block.ScsiStatus = exc.status
            sense = exc.sense
            fixed = bytes([0x70, 0, sense.key, 0, 0, 0, 0, 10, 0, 0, 0, 0, sense.asc, sense.ascq])
            ctypes.memmove(request.sense, fixed + bytes(4), 18)
            return 1
        block.ScsiStatus = 0
        if answer:
            ctypes.memmove(block.DataBuffer, answer, len(answer))
        block.DataTransferLength = len(answer) if answer else size
        return 1


class Manager:
    """The configuration manager of Windows, which lists the device interfaces."""

    def __init__(self, paths: list[str]) -> None:
        self.paths = paths

    def _list(self) -> str:
        return "".join(path + "\0" for path in self.paths) + "\0"

    def CM_Get_Device_Interface_List_SizeW(self, size: object, *others: object) -> int:
        size._obj.value = len(self._list())  # type: ignore[attr-defined]
        return windows.CR_SUCCESS

    def CM_Get_Device_Interface_ListW(
        self, guid: object, device: object, buffer: object, size: int, flags: int
    ) -> int:
        listed = self._list()
        if size < len(listed):
            return windows.CR_BUFFER_SMALL
        for index, character in enumerate(listed):
            buffer[index] = character  # type: ignore[index]
        return windows.CR_SUCCESS


@pytest.fixture
def kernel(monkeypatch: pytest.MonkeyPatch) -> Kernel:
    """Windows, pretended: one simulated burner, ``E:``."""
    pretend = Kernel(SimulatedDrive(settle_polls=0))
    monkeypatch.setattr(windows, "_kernel32", lambda: pretend)
    monkeypatch.setattr(windows, "_cfgmgr32", lambda: Manager([INTERFACE]))
    monkeypatch.setattr(windows, "_last_error", lambda: pretend.last_error)
    monkeypatch.setattr(windows, "_LOCK_PAUSE", 0.0)
    return pretend


class TestWhatWindowsDocuments:
    def test_the_control_codes(self) -> None:
        # CTL_CODE(device type, function, method, access)
        def control(device: int, function: int, method: int, access: int) -> int:
            return (device << 16) | (access << 14) | (function << 2) | method

        assert control(0x04, 0x405, 0, 3) == windows.IOCTL_SCSI_PASS_THROUGH_DIRECT
        assert control(0x2D, 0x500, 0, 0) == windows.IOCTL_STORAGE_QUERY_PROPERTY
        assert control(0x2D, 0x420, 0, 0) == windows.IOCTL_STORAGE_GET_DEVICE_NUMBER
        assert control(0x02, 0x17, 0, 3) == windows.IOCTL_CDROM_EXCLUSIVE_ACCESS
        assert control(0x09, 6, 0, 0) == windows.FSCTL_LOCK_VOLUME
        assert control(0x09, 7, 0, 0) == windows.FSCTL_UNLOCK_VOLUME
        assert control(0x09, 8, 0, 0) == windows.FSCTL_DISMOUNT_VOLUME

    @pytest.mark.skipif(ctypes.sizeof(ctypes.c_void_p) != 8, reason="the 64-bit layout")
    def test_the_layout_of_a_command(self) -> None:
        block = windows.ScsiPassThroughDirect
        assert ctypes.sizeof(block) == 56
        assert (block.CdbLength.offset, block.DataIn.offset) == (6, 8)
        assert (block.DataTransferLength.offset, block.TimeOutValue.offset) == (12, 16)
        assert (block.DataBuffer.offset, block.SenseInfoOffset.offset) == (24, 32)
        assert block.Cdb.offset == 36
        assert windows.PassThroughRequest.sense.offset == 60

    def test_the_other_structures(self) -> None:
        assert ctypes.sizeof(windows.CdromExclusiveAccess) == 8
        assert ctypes.sizeof(windows.CdromExclusiveLock) == 72
        assert ctypes.sizeof(windows.CdromExclusiveLockState) == 65
        assert ctypes.sizeof(windows.StoragePropertyQuery) == 12
        assert ctypes.sizeof(windows.StorageDeviceNumber) == 12
        assert windows.StorageAdapterDescriptor.MaximumTransferLength.offset == 8

    def test_the_class_of_the_optical_drives(self) -> None:
        assert str(windows.CDROM_INTERFACE) == "53f56308-b6bf-11d0-94f2-00a0c91efb8b"
        assert windows.CALLER_NAME.isalnum()  # Windows takes letters, digits and spaces only


class TestTheDrives:
    def test_the_drive_is_listed_with_its_letter_and_its_name(self, kernel: Kernel) -> None:
        assert windows.optical_drives() == [(INTERFACE, "E")]
        (drive,) = windows.drives()
        assert drive.address == INTERFACE and drive.location == "E:"
        assert drive.name == "BDSTYLER SIMULATED BD-R"  # what the drive answered
        assert drive.label == "E: — BDSTYLER SIMULATED BD-R"
        assert kernel.handles == {} and kernel.memory == {}  # everything opened is closed

    def test_a_drive_that_cannot_be_asked_is_named_by_its_path(self, kernel: Kernel) -> None:
        kernel.holder, kernel.holder_handle = b"Another", -1
        assert windows.drives()[0].name == "HL-DT-ST BD-RE BU40N"

    def test_a_machine_without_an_optical_drive(
        self, kernel: Kernel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(windows, "_cfgmgr32", lambda: Manager([]))
        assert windows.drives() == []

    def test_the_drive_is_opened_with_its_letter(self, kernel: Kernel) -> None:
        transport = windows.open_drive(Drive(INTERFACE, "x", "E:"))
        assert transport.letter == "E"
        transport.close()
        without = windows.open_drive(Drive(INTERFACE, "x"))
        assert without.letter is None
        without.close()

    def test_a_drive_that_has_gone(self, kernel: Kernel) -> None:
        kernel.missing = True
        with pytest.raises(TransportError) as refusal:
            WindowsTransport(INTERFACE)
        assert refusal.value.code == 2 and not refusal.value.denied


class TestTheCommands:
    def test_what_the_drive_answers_comes_back(self, kernel: Kernel) -> None:
        transport = WindowsTransport(INTERFACE, "E")
        identity = Mmc(transport).inquiry()
        assert (identity.vendor, identity.product) == ("BDSTYLER", "SIMULATED BD-R")
        assert transport.max_transfer == 64 * 1024
        transport.close()
        assert kernel.handles == {} and kernel.memory == {}

    def test_what_the_drive_refuses_comes_back_as_its_sense(self, kernel: Kernel) -> None:
        kernel.drive.loaded = False
        transport = WindowsTransport(INTERFACE)
        with pytest.raises(ScsiError) as refusal:
            Mmc(transport).test_unit_ready()
        assert refusal.value.sense.no_medium
        transport.close()

    def test_a_command_is_checked_before_it_is_sent(self, kernel: Kernel) -> None:
        transport = WindowsTransport(INTERFACE)
        with pytest.raises(ValueError, match="one way only"):
            transport.execute(bytes(10), data_in=8, data_out=b"12345678")
        with pytest.raises(ValueError, match="6 to 16 bytes"):
            transport.execute(bytes(5))
        transport.close()
        with pytest.raises(TransportError, match="closed"):
            transport.execute(bytes(6))

    def test_an_adapter_that_carries_little(self, kernel: Kernel) -> None:
        kernel.max_transfer = 32 * 1024
        transport = WindowsTransport(INTERFACE)
        assert transport.max_transfer == 32 * 1024
        transport.close()

    def test_the_disc_is_examined_through_windows(self, kernel: Kernel) -> None:
        transport = WindowsTransport(INTERFACE)
        disc, target = engine.examine(Mmc(transport))
        assert disc.state is DiscState.BLANK and target is not None
        transport.close()


class TestTheClaim:
    def test_the_drive_and_its_volume_are_taken_then_given_back(self, kernel: Kernel) -> None:
        transport = WindowsTransport(INTERFACE, "E")
        transport.claim()
        assert kernel.holder == b"BDStyler" and transport.exclusive_holder() == "BDStyler"
        assert kernel.volume_locked and kernel.dismounted
        assert kernel.execution_states == [windows.ES_CONTINUOUS | windows.ES_SYSTEM_REQUIRED]
        transport.claim()  # twice is once
        transport.release()
        assert kernel.holder is None and not kernel.volume_locked
        assert kernel.execution_states[-1] == windows.ES_CONTINUOUS  # the machine may sleep again
        assert transport.exclusive_holder() is None
        transport.close()
        assert kernel.handles == {}

    def test_closing_gives_everything_back(self, kernel: Kernel) -> None:
        transport = WindowsTransport(INTERFACE, "E")
        transport.claim()
        transport.close()
        assert kernel.holder is None and not kernel.volume_locked and kernel.handles == {}

    def test_a_volume_that_the_system_still_looks_at_is_waited_for(self, kernel: Kernel) -> None:
        kernel.files_open = 3
        transport = WindowsTransport(INTERFACE, "E")
        transport.claim()
        assert kernel.volume_locked
        transport.close()

    def test_files_of_the_disc_that_stay_open(self, kernel: Kernel) -> None:
        kernel.files_open = 1000
        transport = WindowsTransport(INTERFACE, "E")
        with pytest.raises(TransportError) as refusal:
            transport.claim()
        assert refusal.value.in_use
        assert kernel.holder is None and len(kernel.handles) == 1  # only the drive itself
        transport.close()

    def test_a_drive_that_another_program_holds(self, kernel: Kernel) -> None:
        kernel.holder, kernel.holder_handle = b"Another burner", -1
        transport = WindowsTransport(INTERFACE, "E")
        with pytest.raises(TransportError, match="held by Another burner") as refusal:
            transport.claim()
        assert refusal.value.in_use
        assert not kernel.volume_locked  # the volume was given back
        transport.close()

    def test_a_drive_without_a_letter(self, kernel: Kernel) -> None:
        transport = WindowsTransport(INTERFACE)
        transport.claim()
        assert kernel.holder == b"BDStyler" and not kernel.volume_locked
        transport.close()


class TestABurnThroughWindows:
    def test_the_whole_burn(self, kernel: Kernel, tmp_path: Path) -> None:
        image = tmp_path / "image.iso"
        image.write_bytes(bytes(range(256)) * 8 * 70 + b"end")
        backend = engine.MmcBackend(windows.drives, windows.open_drive)
        (drive,) = backend.drives()
        assert backend.disc(drive).state is DiscState.BLANK
        report = backend.burn(image, drive, BurnOptions())
        assert report.verified is True and report.closed and report.ejected
        data = image.read_bytes()
        assert kernel.drive.image == data + bytes(-len(data) % 2048)
        assert kernel.holder is None and not kernel.volume_locked and kernel.dismounted
        assert kernel.handles == {} and kernel.memory == {}
