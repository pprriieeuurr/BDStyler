# `bdmvkit` + `udfkit` spike

Throwaway experiment from 2026-12-02: make an interactive Blu-ray disc from a BDStyler project with
[`bdmvkit`](https://github.com/kajisho5/bdmvkit) (`BDMV/` folder) and
[`udfkit`](https://github.com/kajisho5/udfkit) (UDF 2.50 ISO image), then have it read back by independent
judges.

**Results, measurements and decisions: [docs/SPIKE_BDMVKIT.md](../../docs/SPIKE_BDMVKIT.md).**

These scripts **are not part of the `bdstyler` package**: they are neither installed nor run by `pytest`.
They are only checked by `ruff` (rules `E501` and `RUF059` relaxed for `spikes/**`).

## Three environments, three roles

| Environment | Contains | Scripts that run in it |
| --- | --- | --- |
| **project venv** (`.venv`) | PySide6 + `bdstyler` | `make_plan.py` (Qt rasterization of the menus) |
| **isolated spike venv** | **only** `bdmvkit` + `udfkit` (+ pip), see [`requirements-spike.txt`](requirements-spike.txt) | `build_disc.py`, `measure_inproc.py`, `python -m udfkit …` |
| **any Python ≥ 3.11** (`python -I`) | nothing (standard library) | `bdparse.py`, `check_semantics.py`, `udfcheck.py`, `fix_ats.py`, `big_file_test.py` |

`ffmpeg` (with `libx264`) and `ffprobe` must be on the `PATH`; `ig_reconstruct.py` and
`make_source_media.py` use them too. The build used here (9.0.2, gyan.dev "full") includes `libbluray`,
which makes it possible to open the disc produced with `ffprobe bluray:<folder or .iso>`.

## The scripts

| Script | Role | Depends on |
| --- | --- | --- |
| `make_source_media.py` | makes two test video sources (1080p 23.976 fps, two audio tracks) | ffmpeg |
| `make_plan.py` | **"BDStyler" half**: project → Qt rasterization → `plan.json` + PNG (background, 3 states per button) | project venv |
| `build_disc.py` | **"libraries" half**: `plan.json` → `BDMV/` (bdmvkit) → ISO (udfkit) | isolated venv, ffmpeg |
| `fix_ats.py` | rewrites the ATS of a `.m2ts` from its PCRs (see the report) | stdlib |
| `bdparse.py` | **judge no. 1**: second reader of `index.bdmv`, `MovieObject.bdmv`, MPLS, CLPI, M2TS, IG | stdlib |
| `check_semantics.py` | **judge no. 2**: does the disc read back do what the plan asks? (109 checks) | stdlib + `bdparse.py` |
| `udfcheck.py` | **judge no. 3**: independent analysis of the UDF structures of an image | stdlib |
| `ig_reconstruct.py` | **judge no. 4**: decodes the buttons of the IG stream and compares them with the source PNGs | stdlib + ffmpeg |
| `big_file_test.py` | `udfkit` facing files over 2 GiB / 4 GiB (Windows) | isolated venv (`build`) |
| `measure_inproc.py` | memory peak of `udfkit`, measured **inside** the process (Windows) | isolated venv |
| `validate_pipeline.py` | **the package's pipeline** (`compile_project` → `BdmvkitWriter` → `UdfkitBackend`) read back by `check_semantics`, `udfcheck` and libbluray | project venv with `.[dev,disc]` |

Since the integration into the package (`src/bdstyler/bdmv/`, `src/bdstyler/encoders/iso.py`),
`make_plan.py`, `build_disc.py` and `fix_ats.py` are **traces of the original spike**: the production code
is elsewhere. To revalidate after a change (new version of `bdmvkit`, change to the writer…), run
`validate_pipeline.py`.

## Reproducing the test disc

PowerShell, from the root of the repository; `<tmp>` is an empty work folder outside the repository.

```powershell
# 0. Test media (at least 180 s: libbluray does not list shorter PlayLists)
python -I spikes\bdmvkit\make_source_media.py <tmp>\media 200 185

# 1. Neutral plan (project venv): sample project -> plan.json + PNG
.venv\Scripts\python spikes\bdmvkit\make_plan.py --media <tmp>\media --out <tmp>\plan

# 2. Isolated venv, with only the two pinned packages
python -m venv <tmp>\venv
<tmp>\venv\Scripts\python -m pip install --require-hashes --no-deps -r spikes\bdmvkit\requirements-spike.txt

# 3. BDMV folder (--fast: fast encoding, NOT BD compliant; never use it for a real disc)
<tmp>\venv\Scripts\python -I spikes\bdmvkit\build_disc.py <tmp>\plan\plan.json <tmp>\disc --fast --no-iso

# 4. Fix the ATS of each clip
foreach ($f in Get-ChildItem <tmp>\disc\BDMV\STREAM\*.m2ts) { python -I spikes\bdmvkit\fix_ats.py $f.FullName }

# 5. ISO image (the CLI also writes the SHA-256 manifest that `udfkit verify` requires)
<tmp>\venv\Scripts\python -I -m udfkit bluray <tmp>\disc <tmp>\disc.iso --label BDSTYLER_SPIKE
<tmp>\venv\Scripts\python -I -m udfkit verify <tmp>\disc.iso
```

The same with **the package's code** (one command, project venv; `--draft` = fast, non-compliant encoding,
remove the option for real H.264 High @ 4.1):

```powershell
.venv\Scripts\python spikes\bdmvkit\validate_pipeline.py --media <tmp>\media --out <tmp>\package --draft --analyze
```

`--analyze` first runs the sources through the ffprobe analysis, like the import in the interface
(compliance report shown, compliant AC-3 copied).

Then the judges, one by one:

```powershell
python -I spikes\bdmvkit\bdparse.py <tmp>\disc                                   # detailed report
python -I spikes\bdmvkit\check_semantics.py <tmp>\plan\plan.json <tmp>\disc      # 109 checks
python -I spikes\bdmvkit\udfcheck.py <tmp>\disc.iso                              # UDF structures
python -I spikes\bdmvkit\ig_reconstruct.py <tmp>\disc\BDMV\STREAM\00003.m2ts <tmp>\plan\plan.json 0 <tmp>\ig.png
ffprobe -hide_banner "bluray:<tmp>\disc"                                         # libbluray: folder
ffprobe -hide_banner -playlist 3 "bluray:<tmp>\disc.iso"                         # libbluray: ISO, main menu
```

Paths containing spaces must be quoted. The complete test disc (media, clips, BDMV and the 605 MB ISO)
takes ≈ 2.5 GB: delete it after use.
