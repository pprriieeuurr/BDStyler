"""Spike : mémoire de pointe RÉELLE d'udfkit (mesurée depuis le processus Python lui-même, Windows).

    <venv_spike>\\Scripts\\python -I measure_inproc.py <dossier_BDMV_racine> <image.iso>

Sous Windows, ``venv\\Scripts\\python.exe`` est un lanceur qui démarre l'interpréteur réel comme processus fils :
mesurer le pid du lanceur donne un chiffre faux. Ici on interroge le processus courant après l'écriture.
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
    )  # pseudo-handle (-1) : valeur 64 bits non signée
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
print(f"durée {elapsed:.1f} s | débit {out.stat().st_size / elapsed / 2**20:,.0f} Mio/s")
print(
    f"working set de départ {before.WorkingSetSize / 2**20:.0f} Mio -> pic {after.PeakWorkingSetSize / 2**20:.0f} Mio | pic mémoire validée (commit) {after.PeakPagefileUsage / 2**20:.0f} Mio"
)
