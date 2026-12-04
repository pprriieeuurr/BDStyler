# `bdmvkit` + `udfkit` spike (archived)

Experiment of 2026-12-02: make an interactive Blu-ray disc from a BDStyler project with
[`bdmvkit`](https://github.com/kajisho5/bdmvkit) (`BDMV/` folder) and
[`udfkit`](https://github.com/kajisho5/udfkit) (UDF 2.50 ISO image), then have it read back by independent
judges.

**Results, measurements and decisions: [docs/SPIKE_BDMVKIT.md](../../docs/SPIKE_BDMVKIT.md).**

Archived on 2026-12-04: what the spike proved now lives in the package. Its scripts stay in the history
of the repository, as they were at
[`2a5010a`](https://github.com/pprriieeuurr/BDStyler/tree/2a5010a/spikes/bdmvkit):

| Spike script | Now |
| --- | --- |
| `make_plan.py` | `bdmv/plan.py` (`compile_project`) and `gui/menu_raster.py` |
| `build_disc.py` | `bdmv/bdmvkit_writer.py` and `encoders/iso.py` |
| `fix_ats.py` | `bdmv/ats.py` |
| `bdparse.py` (judge no. 1) | `diagnostics/bdparse.py` |
| `check_semantics.py` (judge no. 2) | `diagnostics/semantics.py`, its expectations derived from the plan by `diagnostics/expectations.py` |
| `udfcheck.py` (judge no. 3) | `diagnostics/udfcheck.py` |
| `ig_reconstruct.py` (judge no. 4) | `diagnostics/ig_pictures.py` |
| `measure_inproc.py` | none: a measurement of the peak memory of `udfkit`, recorded in docs/SPIKE_BDMVKIT.md §5.4 |

The judges of `bdstyler.diagnostics` read back every disc that the integration tests make
(`tests/integration`), in the CI job with ffmpeg.

## What remains here

These scripts **are not part of the `bdstyler` package**: they are neither installed nor run by `pytest`.
They are only checked by `ruff` (rules `E501` and `RUF059` relaxed for `spikes/**`).

| Script | Role | Runs with |
| --- | --- | --- |
| `make_source_media.py` | makes two test video sources (1080p 23.976 fps, two audio tracks) | ffmpeg |
| `validate_pipeline.py` | a disc of real length made by **the package** (`compile_project` → `BdmvkitWriter` → `UdfkitBackend`), read back by the judges of `bdstyler.diagnostics` and by libbluray | project venv with `.[dev,disc]`, ffmpeg |
| `big_file_test.py` | `udfkit` facing files over 2 GiB and 4 GiB, and its peak memory (Windows) | `make`: any Python; `build`: a Python with `udfkit`, such as the isolated venv of [`requirements-spike.txt`](requirements-spike.txt) |

## Validating the package on a disc of real length

PowerShell, from the root of the repository; `<tmp>` is an empty work folder outside the repository.

```powershell
# Test media (at least 180 s: libbluray does not list shorter PlayLists)
python -I spikes\bdmvkit\make_source_media.py <tmp>\media 200 185

# Disc, image, judges (--draft: fast encoding, NOT BD compliant; remove it for real H.264 High @ 4.1)
.venv\Scripts\python spikes\bdmvkit\validate_pipeline.py --media <tmp>\media --out <tmp>\package --draft --analyze
```

`--analyze` first runs the sources through the ffprobe analysis, like the import in the interface
(compliance report shown, compliant AC-3 copied); `--all` also lists the checks that pass. `ffmpeg` needs
`libx264`, and `ffprobe` needs `libbluray` for the last two checks.

Paths containing spaces must be quoted. The work folder takes about 1.2 GB in draft mode: delete it after use.
