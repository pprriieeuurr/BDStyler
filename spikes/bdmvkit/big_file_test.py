"""Spike : udfkit face aux gros fichiers (> 2 Gio, > 4 Gio) : exactitude de l'image et mémoire de pointe (Windows).

    python -I big_file_test.py make  <dossier_faux_disque> <manifeste.json>
    python -I big_file_test.py build <dossier_faux_disque> <image.iso> <python_du_venv_spike>

``make`` écrit des .m2ts pseudo-aléatoires de tailles *non alignées* à cheval sur les frontières 2^31 et 2^32
et enregistre leur SHA-256. ``build`` lance `udfkit bluray` dans un processus séparé et mesure son pic de
mémoire (PeakWorkingSetSize) par interrogation. La comparaison des empreintes se fait ensuite sur l'image montée.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

SIZES = {  # fichier -> taille en octets (volontairement non multiple de 2048)
    "BDMV/STREAM/00001.m2ts": (1 << 32) + 123_456,  # 4 Gio + 123 456 o : franchit la limite 32 bits
    "BDMV/STREAM/00002.m2ts": (1 << 31) + 777,  # 2 Gio + 777 o : franchit la limite signée 32 bits
    "BDMV/STREAM/00003.m2ts": 1_000_003,  # témoin « petit »
    "BDMV/index.bdmv": 156,
}


def make(root: Path, manifest: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    out: dict[str, dict] = {}
    for rel, size in SIZES.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        t0 = time.perf_counter()
        with target.open("wb") as handle:
            left = size
            while left:
                chunk = os.urandom(min(left, 16 << 20))
                handle.write(chunk)
                digest.update(chunk)
                left -= len(chunk)
        out[rel] = {"size": size, "sha256": digest.hexdigest().upper()}
        print(f"  {rel:28s} {size:>14,} o  ({time.perf_counter() - t0:5.1f} s)")
    (root / "CERTIFICATE").mkdir(exist_ok=True)
    manifest.write_text(json.dumps(out, indent=1), encoding="utf-8")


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


def build(root: Path, iso: Path, python: str) -> int:
    kernel32, psapi = (
        ctypes.WinDLL("kernel32", use_last_error=True),
        ctypes.WinDLL("psapi", use_last_error=True),
    )
    kernel32.OpenProcess.restype = wintypes.HANDLE
    cmd = [python, "-I", "-m", "udfkit", "bluray", str(root), str(iso), "--label", "BIG_TEST"]
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    handle = kernel32.OpenProcess(
        0x1000 | 0x0400, False, proc.pid
    )  # QUERY_LIMITED_INFORMATION | QUERY_INFORMATION
    peak = 0
    while proc.poll() is None:
        counters = COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        if handle and psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            peak = max(peak, counters.PeakWorkingSetSize)
        time.sleep(0.02)
    out, err = proc.communicate()
    elapsed = time.perf_counter() - t0
    print(out.strip()[-600:])
    if err.strip():
        print("stderr :", err.strip()[-600:])
    print(
        f"code retour {proc.returncode} | durée {elapsed:.1f} s | pic mémoire (working set) {peak / 2**20:,.0f} Mio"
    )
    if iso.exists():
        print(f"image : {iso.stat().st_size:,} octets")
    return proc.returncode


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "make":
        make(Path(sys.argv[2]), Path(sys.argv[3]))
    elif action == "build":
        sys.exit(build(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]))
