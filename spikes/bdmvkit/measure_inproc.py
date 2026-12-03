"""Spike: REAL peak memory of udfkit (measured from the Python process itself, Windows).

    <spike_venv>\\Scripts\\python -I measure_inproc.py <BDMV_root_folder> <image.iso>

On Windows, ``venv\\Scripts\\python.exe`` is a launcher that starts the real interpreter as a child process:
measuring the launcher's pid gives a wrong figure. Here the current process is queried after the writing.
"""

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

from udfkit import bluray


class COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def snapshot() -> COUNTERS:
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = (
        wintypes.HANDLE
    )  # pseudo-handle (-1): unsigned 64-bit value
    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(COUNTERS),
        wintypes.DWORD,
    ]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    counters = COUNTERS()
    counters.cb = ctypes.sizeof(counters)
    if not psapi.GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters


src, out = Path(sys.argv[1]), Path(sys.argv[2])
before = snapshot()
t0 = time.perf_counter()
stats = bluray.write_image(str(src), str(out), "BIG_TEST")
elapsed = time.perf_counter() - t0
after = snapshot()
print({k: v for k, v in stats.items() if k != "extents"})
print(f"duration {elapsed:.1f} s | throughput {out.stat().st_size / elapsed / 2**20:,.0f} MiB/s")
print(
    f"starting working set {before.WorkingSetSize / 2**20:.0f} MiB -> peak {after.PeakWorkingSetSize / 2**20:.0f} MiB | peak committed memory (commit) {after.PeakPagefileUsage / 2**20:.0f} MiB"
)
