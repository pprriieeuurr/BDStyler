"""Spike: udfkit facing big files (> 2 GiB, > 4 GiB): correctness of the image and peak memory (Windows).

    python -I big_file_test.py make  <fake_disc_folder> <manifest.json>
    python -I big_file_test.py build <fake_disc_folder> <image.iso> <spike_venv_python>

``make`` writes pseudo-random .m2ts files of *unaligned* sizes straddling the 2^31 and 2^32 boundaries
and records their SHA-256. ``build`` runs `udfkit bluray` in a separate process and measures its peak
memory (PeakWorkingSetSize) by polling. The hashes are then compared on the mounted image.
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

SIZES = {  # file -> size in bytes (deliberately not a multiple of 2048)
    "BDMV/STREAM/00001.m2ts": (1 << 32) + 123_456,  # 4 GiB + 123,456 B: crosses the 32-bit limit
    "BDMV/STREAM/00002.m2ts": (1 << 31) + 777,  # 2 GiB + 777 B: crosses the signed 32-bit limit
    "BDMV/STREAM/00003.m2ts": 1_000_003,  # "small" control file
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
        f"return code {proc.returncode} | duration {elapsed:.1f} s | peak memory (working set) {peak / 2**20:,.0f} MiB"
    )
    if iso.exists():
        print(f"image: {iso.stat().st_size:,} bytes")
    return proc.returncode


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "make":
        make(Path(sys.argv[2]), Path(sys.argv[3]))
    elif action == "build":
        sys.exit(build(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]))
