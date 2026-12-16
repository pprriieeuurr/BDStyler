# `bdmvkit` + `udfkit` spike: report

> Carried out on 2026-12-02 · Windows 11 ARM64 · Python 3.15 (ARM64) · ffmpeg 9.0.2 "full" (gyan.dev, with
> `libx264` and `libbluray`).
> Question asked: *can a real interactive Blu-ray disc (`BDMV/` folder + UDF 2.50 ISO) be made from a
> BDStyler project with these two libraries, and what remains to be proven?*
> Levels of evidence **A to D**: see [BLURAY_MENUS.md](BLURAY_MENUS.md) §1 — **D = executed and measured here**.
> Scripts and instructions: [`spikes/bdmvkit/`](../spikes/bdmvkit/README.md), archived on 2026-12-04: the
> scripts of this report are kept at commit [`2a5010a`][spike-2a5010a], and its four judges now live in the
> package (`src/bdstyler/diagnostics/`), where they read back every disc of the integration tests.

## 1. Verdict

**Option D confirmed**: `BdmvWriter` interface + `bdmvkit` as the first adapter, `udfkit` for the ISO.

* ✅ A BDStyler project (2 titles, 2 menus, 9 buttons) became a complete `BDMV/` folder, then a 605 MB ISO,
  in about forty seconds of computation.
* ✅ libbluray 1.5.1 opens the folder **and** the ISO; a second reader, written from the documentation,
  passes 109 checks; Windows mounts the ISO and each file has the same SHA-256 as the source.
* ❌ **No set-top player and no menu player** has read this disc: navigation is only checked *statically*.
  **No claim of hardware compatibility is made.**

**Three conditions before any promise of compatibility:**

1. **ATS** — ffmpeg writes arrival timestamps that bear no relation to time. A pure Python fix is written and
   validated ([`fix_ats.py`][fix_ats-2a5010a]); it remains to integrate it and prove it on a
   player.
2. **DTS of the IG stream** — the menu's PES only have a PTS. **Unresolved**: we will have to write these PES
   ourselves.
3. **Real playback** — at least one set-top player, and a player that executes HDMV menus.

## 2. Demonstrated / not demonstrated

| Claim | Status | Evidence |
| --- | --- | --- |
| A BDStyler project compiles into a complete BDMV folder | ✅ **D** | `make_plan.py` → `build_disc.py`: 2 titles, 2 menus, 9 buttons, 4 clips, 4 PlayLists, 4 CLPI |
| libbluray 1.5.1 reads the folder | ✅ **D** | `ffprobe bluray:<folder>`: "2 usable playlists" (`00001.mpls` 0:03:20, `00002.mpls` 0:03:05) |
| libbluray reads the ISO (through libudfread) | ✅ **D** | `ffprobe bluray:<iso>` |
| The navigation files follow the structure of the format | ✅ **D** | second reader `bdparse.py`: consistent lengths and sizes, valid PAT/PMT CRCs, 0 sync errors, exact RLE |
| The disc does what the project asks | ✅ **D** (static) | `check_semantics.py`: **109 / 109** |
| The button images of the IG stream are faithful to the source PNGs | ✅ **D** | `ig_reconstruct.py`: maximum error of 8/255 per channel |
| The ISO is UDF 2.50 with a metadata partition | ✅ **D** | `udfcheck.py` + `udfkit verify` |
| Windows reads the ISO back identically, files > 4 GiB included | ✅ **D** | SHA-256 of each file |
| Menu navigation works | ❓ **not proven** | no available tool executes the HDMV virtual machine |
| The disc plays on a set-top player | ❌ **not tested** | — |
| The timestamps follow the decoder model | ⚠️ **defects found** | wrong ATS (fixable), IG PES without DTS (unresolved) |

## 3. Framework and safeguards

* **Authorization**: installing two recent PyPI packages in an isolated venv was proposed, then accepted
  ("Oui, lance le spike", i.e. "yes, run the spike") before any trial. Nothing else was installed.
* **Isolation**: the spike's venv is **outside the repository** (temporary folder of the session) and only
  contains `bdmvkit 0.8.0`, `udfkit 0.2.1` and `pip`. The project's venv received none of these packages; the
  dependency list of `pyproject.toml` is unchanged (only a `ruff` rule for `spikes/**` was added).
* **Pinning**: `py3-none-any` wheels (pure Python, **no dependencies**), SHA-256 hashes in
  [`requirements-spike.txt`](../spikes/bdmvkit/requirements-spike.txt) (`pip install --require-hashes --no-deps`).
* **Minimal audit** — a search for patterns in the two installed packages, **not a security review**: only
  `bdmvkit/encode.py` launches processes (`ffmpeg`/`ffprobe`, argument lists, never `shell=True`); no
  occurrence of `socket`, `urllib`, `http.client`, `requests`, `eval(`, `exec(`, `os.system`, `__import__`,
  `ctypes`, `pickle`, `marshal`, `base64`, `importlib`, `webbrowser`; the only file deletions are that of a
  temporary file (`encode.py`) and that of the partial image on failure (`udfkit`). The code of `hdmv.py`,
  `nav.py` and `igs.py` had also been read directly (BLURAY_MENUS §1).
* **Media**: synthetic sources made by ffmpeg (`lavfi`) — no third-party media.
* **Cleanup**: about 21 GB of temporary files deleted; only the artifacts of §12 are kept.

## 4. Experimental pipeline

```
BDStyler project (models)
   │  make_plan.py        project venv (PySide6 + bdstyler): Qt rasterization with the SAME code as the editor
   ▼
plan.json + png/          ← "neutral plan" boundary: title numbers, resolved actions, 1 background + 3 images / button
   │  build_disc.py       ISOLATED venv (bdmvkit + udfkit): ffmpeg/x264 encoding, MPLS, CLPI, index, MovieObject, IG
   ▼
disc/BDMV  ──fix_ats.py──▶  fixed disc  ──python -m udfkit bluray──▶  disc.iso (+ SHA-256 manifest)
   │
   └─ judges: bdparse · check_semantics · udfcheck · ig_reconstruct · ffprobe bluray: (libbluray)
              · Windows mount + SHA-256 · udfkit verify
```

The "neutral plan" boundary is the architectural point to remember: the BDStyler half does not know
`bdmvkit`, the library half does not know Qt. It is exactly the planned `BdmvWriter` interface.

## 5. Results

### 5.1 Disc produced

| Item | Size | Contents |
| --- | --- | --- |
| `STREAM/00001.m2ts` | 314,019,840 bytes | movie, 200 s, H.264 1080p 23.976 fps, 2 × AC-3 |
| `STREAM/00002.m2ts` | 290,310,144 bytes | bonus, 185 s |
| `STREAM/00003.m2ts` | 147,456 bytes | main menu: still picture held for 1.001 s + IG stream |
| `STREAM/00004.m2ts` | 86,016 bytes | chapter menu |
| `PLAYLIST/0000{1..4}.mpls` | 214 / 186 / 170 / 170 bytes | one PlayList per clip |
| `CLIPINF/0000{1..4}.clpi` | 1,516 / 1,424 / 352 / 352 bytes | one CLPI per clip (EP_map) |
| `index.bdmv`, `MovieObject.bdmv` | 156 and 338 bytes | + copies in `BACKUP/` |
| Empty folders | — | `AUXDATA`, `BDJO`, `JAR`, `META`, `CERTIFICATE/BACKUP` |
| **ISO image** | **605,491,200 bytes** | 295,650 sectors of 2,048 bytes, 24 files, 15 folders |

### 5.2 HDMV program read back from the disc

First Playback → object 4, Top Menu → object 5, four titles: 1 = movie (object 0), 2 = bonus (object 1),
3 = main menu (object 2, interactive), 4 = chapter menu (object 3, interactive). According to `bdparse.py`,
none of the nine objects masks the "Menu" button or title search.

| Object | Role | Disassembled commands |
| --- | --- | --- |
| 0 | title 1, the movie | `MOVE GPR[5],#0` · `PLAY_PL #1` · `JUMP_TITLE #3` |
| 1 | title 2, the bonus | `MOVE GPR[5],#0` · `PLAY_PL #2` · `JUMP_TITLE #3` |
| 2 | title 3, main menu | `MOVE GPR[1],#3` · `PLAY_PL #3` |
| 3 | title 4, chapter menu | `MOVE GPR[1],#4` · `PLAY_PL #4` |
| 4 | First Playback | `JUMP_TITLE #3` |
| 5 | Top Menu ("Menu" key) | `JUMP_TITLE #3` |
| 6 – 8 | chapters 1 to 3 of the movie | `MOVE GPR[5],#0` · `PLAY_PL_PM #1,#k` (k = 0, 1, 2) · `JUMP_TITLE #3` |

Registers used by `bdmvkit` (code of `nav.py`): GPR 1 = number of the last menu shown, GPR 2 = button to
select when a menu opens, GPR 4 = override of the end-of-title action, GPR 5 = "the link chose the streams,
the title keeps them". Going back to the menu at the end of a title is therefore a `JUMP_TITLE` that follows
the `PLAY_PL` in the movie object: this is **to be checked at run time** (BLURAY_MENUS §2, level C).

### 5.3 Judges

| Judge | What it checks | Independence | Result |
| --- | --- | --- | --- |
| libbluray 1.5.1 — `ffprobe bluray:<folder>` | opening, usable PlayLists, streams of title 1 | reference implementation | ✅ 2 usable PlayLists; H.264 1920 × 1080, 23.976 fps; 2 × AC-3 |
| libbluray 1.5.1 — `ffprobe bluray:<iso>` | same, through libudfread; menu clip (`-playlist 3`) | same | ✅ 1.001 s clip; IG stream (PID `0x1400`, type `0x91`) recognized but not decoded by ffmpeg (expected) |
| `bdparse.py` | binary structure of `index`, `MovieObject`, MPLS, CLPI, M2TS, IG | written from the documentation, without reusing `bdmvkit` | ✅ consistent lengths and sizes; valid PAT/PMT CRCs; 0 sync errors; exact RLE |
| `check_semantics.py` | does the disc do what the plan asks (index, title ends, buttons, neighbors, chapters, EP_map = real keyframes, `BACKUP` copies) | compares the JSON plan with the disc read back by `bdparse` | ✅ **109 / 109** |
| `udfcheck.py` | UDF structures of the image | independent parser | ✅ no anomaly; UDF 2.50 + metadata partition |
| Windows mount | readability by a third-party UDF driver | Microsoft driver | ✅ identical SHA-256; files > 4 GiB exact |
| `udfkit verify` | image ↔ manifest | same author as the writer | ✅ "24 files match the manifest" |
| `ig_reconstruct.py` | buttons read back from the IG stream ↔ source PNGs | home-made RLE / YCrCb (BT.709) decoder | ✅ maximum error of 8/255 per channel |
| HDMV virtual machine | real navigation | — | ❌ no tool available |
| set-top player; VLC | real playback | — | ❌ not tried |

UDF structures found by `udfcheck.py`: sequence `BEA01` / `NSR03` / `TEA01`; anchors (AVDP) at sectors 256
and 295,649; PVD, IUVD, PD, LVD, USD, TD descriptors with valid tags and CRCs; partition 0 read-only from
sector 257 (295,392 sectors); two partition maps, one of them a `*UDF Metadata Partition`; domain
`*OSTA UDF Compliant`, declared revision 2.50 (`0x0250`); consistent integrity descriptor (24 files,
15 folders, implementation `*udfkit`).

### 5.4 Measurements

| Measurement | Value |
| --- | --- |
| Encoding the 200 s movie (`--fast`) | 15.8 s |
| Writing the BDMV folder (menus included) | 5.7 s |
| 605 MB ISO image | 0.74 s |
| Full pipeline on the test disc | ≈ 45 s |
| 6.4 GB ISO image (`udfkit` CLI) | 56 s cold · 5.0 s warm |
| Memory peak of `udfkit` | **21 MiB**, measured in the process |
| Files of 4,295,090,752 bytes (2³² + 123,456) and 2,147,484,425 bytes (2³¹ + 777) | read back with exact hashes |

Measurement trap: on Windows, `venv\Scripts\python.exe` is a *launcher* that starts the real interpreter in a
child process; measuring the launcher's pid gives a wrong memory figure (6 MiB) — hence
[`measure_inproc.py`][measure_inproc-2a5010a].

### 5.5 ATS fix

`ffmpeg -f mpegts -mpegts_m2ts_mode 1` writes into the 4-byte header of each packet an ATS equal to
`(position × constant) mod 2³⁰`: a **constant increment of 879,552,550** ticks of a 27 MHz clock, that is a
"regression" at each packet once reduced modulo 2³⁰. A software player ignores it; a set-top player uses it
to pace its buffers.

[`fix_ats.py`][fix_ats-2a5010a] sets ATS = PCR on the packets that carry a PCR and interpolates
linearly between two PCRs (extrapolating at the ends). After the fix, on the four clips: ΔATS = ΔPCR (e.g.
2,252,400 ticks between two PCRs, about 3,627 ticks per packet), **0 regressions**, and the script is
idempotent. Accepted limit: the interpolation assumes a uniform bit rate over ~80 ms; a real multiplexer
schedules the ATS packet by packet according to the buffer model.

### 5.6 IG stream (menus)

See the details in [BLURAY_MENUS.md](BLURAY_MENUS.md) §10.4. In short: PID `0x1400`, type `0x91` after the
PMT fix; `ICS` 1920 × 1080; one palette of 226 entries per menu; `ODS` objects of 560 × 100 (15 for the main
menu, 12 for the chapter menu); **PTS only, no DTS**, `ICS` at the PTS of the first video frame (126,000
ticks of 90 kHz), then +1 tick per segment.

## 6. What the BDStyler model can express with `bdmvkit`

| BDStyler model | `bdmvkit` | Remarks and limits |
| --- | --- | --- |
| `Title` + `Chapter` + audio tracks | `encode_clip` then `Disc.add_title(clip, fps, chapters, audio, end)` | chapters in seconds; the spike forces **stereo AC-3** for all tracks (no analysis of the source); no subtitles tried |
| `Title.end_action` | `end` argument: `title:n`, `menu:id` or `stop` | back to the menu = `JUMP_TITLE` after `PLAY_PL` (to be checked at run time) |
| `Menu` (background, non-button elements) | `Disc.add_menu(id, background.png, buttons, fps, default)` | background **flattened** into an opaque PNG; still menu (1.001 s clip in infinite pause); animated or looping menus **not tried** |
| `Button` with 3 states | `MenuButton(x, y, selected, activated=, normal=)`: 3 RGBA PNGs the size of the button | quantized together into **≤ 255 colors + transparent** per page (226 here): a budget to watch with thumbnails |
| `Navigation` (4 directions) | `nav={up, down, left, right}` | `None` → the button itself ("does not move") |
| `JUMP_TITLE` / `JUMP_MENU` | `title:n` / `menu:id` | without a target, `JUMP_MENU` opens the main menu |
| `PLAY_CHAPTER` | `chapter:n:c` | dedicated movie object: `PLAY_PL_PM` then back to the menu |
| `SET_AUDIO` / `SET_SUBTITLE` | `audio:n`, `subtitle:n\|off`, or `audio=` / `subtitle=` fields executed **before** the jump | a `SET_AUDIO` alone turns off the subtitle display in libbluray (BLURAY_MENUS §10.3); when a title starts, `bdmvkit` imposes its default track, unless the button that starts it chose the tracks itself — the plan reports both cases (step 6) |
| `Project.first_play` | `Disc(first_play=…)` | object 4 |
| "Menu" key | `Disc(title_key="menu:m1")` | object 5 |

Consequences to handle in BDStyler:

* **A single jump per button**: `bdmvkit` executes *one* jump, preceded by an audio/subtitle setting. Extra
  jumps are ignored with a warning in the spike; `models/validation.py` will have to report it and the action
  editor will have to present "settings, then one jump".
* **Audio tracks**: a compliance analysis (`core/compliance.py`) is needed before choosing the codec and the
  number of channels; the spike does none.
* **Color budget**: a menu page only has 255 colors for *all* the states of *all* its buttons; the
  rasterization will have to warn (or reduce) beyond that. Done since: `bdmv/menu_palette.py` chooses the
  colors itself, flat areas exact, instead of letting `bdmvkit` drop bits of every channel — 254 of
  them since release 0.11.0: `bdmvkit` numbers the colors from 1, a 255th takes entry 255 of the
  palette, which the format keeps transparent, and a set-top player then drew no button
  (QUALIFICATION §5).
* **GPR 5 register / SET_STREAM**: the "Choose audio track" action must always carry the desired subtitle
  state (BLURAY_MENUS §10.3).

## 7. Hardware risks, ranked

| # | Risk | Severity | What the spike established | Proposed remedy |
| --- | --- | --- | --- | --- |
| 1 | **IG stream PES without DTS** | 🔴 unresolved | ffmpeg only sets a PTS; segments at +1 tick | write the IG PES ourselves (PTS/DTS computed from the decoding time), validate on a player |
| 2 | **Unusable ATS** | 🟠 fix ready, not proven | observed; `fix_ats.py` gives ΔATS = ΔPCR | integrate as post-processing (tests on a synthetic stream); eventually, ATS scheduled by a real multiplexer |
| 3 | **HDMV virtual machine never executed** | 🟠 | navigation checked statically only | a player able to execute the menus (software with libbluray, or a set-top player) |
| 4 | **Audio-only `SET_STREAM` = subtitles turned off** (libbluray) | 🟡 | `_set_stream` writes the display flag unconditionally | `BdmvWriter`: always encode the subtitle state; validate on hardware |
| 5 | **`fast=True` → Constrained Baseline** | 🟡 | `-profile:v high` is only a ceiling: with the `ultrafast` preset, x264 only uses Baseline tools (ffprobe shows it on the spike's disc) | **never** pass `fast` for a real disc; without it: High @ 4.1 |
| 6 | **Format details to qualify** | 🟡 | `aspect` at 0 in the MPLS; SDT (PID `0x0011`) and null packets added by ffmpeg; `CERTIFICATE/` without `id.bdmv`; phantom `0x1FFF` stream shown by ffprobe | re-read the standard before calling them defects; post-process if needed |
| 7 | **PTS/DTS compliance of video and menus** | 🟡 | not demonstrated; menus as still pictures only | tests on hardware; a buffer verifier to consider |

## 8. Takeaways (traps encountered)

* **libbluray only lists PlayLists of at least 180 s.** "0 usable playlists" was not a defect of the disc:
  diagnosed by bisecting the files, by 701 byte mutations and by sweeping durations. `-playlist N` then reads
  any PlayList, menus included.
* **The community wiki is wrong about the "Set" group**: it is 2 (libbluray `hdmv_insn.h`: `BRANCH = 0`,
  `CMP = 1`, `SET = 2`).
* **`SET_STREAM`**: bit 14 of `dst` (subtitle display) is copied to PSR2 unconditionally; `bdmvkit`'s "off"
  encoding (PG field at 0) works **because of that** (BLURAY_MENUS §10.3).
* **`udfkit.bluray.write_image`** does not write a manifest (the CLI does); without `date=`, the timestamp is
  the current time; the volume label is limited to `A-Z`, `0-9`, `_`, from 1 to 32 characters.
* **Rasterization on Windows**: Qt's `offscreen` platform has no fonts; `make_plan.py` uses `windows` and
  never shows a window.
* **Memory**: measure inside the process, not the pid of the venv launcher (§5.4).
* **Typing**: `mypy` could not run on this machine (application control); no workaround was attempted.
  Typing was therefore only checked by `ruff` and the tests. (Since 2026-12-03, mypy runs in continuous
  integration: see ARCHITECTURE §7.)

## 9. Proposed decisions and next steps

**Decisions** — 1 to 4 **applied on 2026-12-02** after the user's agreement (§12); 5 remains open:

1. ✅ Option **D**: `bdmvkit` and `udfkit` behind `BdmvWriter` / `IsoBackend`, as **optional extras**
   (`bdmvkit`, `udfkit`, `disc`), **pinned to the exact version** in `pyproject.toml` and **with hashes** in
   `requirements-disc.txt`; the core stays "Qt only".
2. ✅ **Direct import** rather than a subprocess: `bdmvkit` is pure Python without dependencies (the isolated
   venv was only a precaution for the evaluation).
3. ✅ **Home-made ATS fix** (`bdmv/ats.py`), applied after `Disc.write` on each `.m2ts`.
4. ✅ **No `fast`** outside tests: it is now called `WriteOptions.draft`, is never enabled by default and the
   result carries a "NOT compliant" warning.
5. ✅ **License**: GPL-3.0-or-later since 2026-12-03 (`LICENSE`, ARCHITECTURE §8), compatible with
   `bdmvkit` (LGPL-3.0-or-later) and `udfkit` (Apache-2.0) (BLURAY_MENUS §11).

**Next steps, in order:**

1. ✅ `bdstyler/bdmv/plan.py`: `DiscPlan` (neutral dataclasses, serializable to JSON) and
   `compile_project(project) → DiscPlan` (numbering, resolved actions, coded warnings).
2. ✅ Rasterization promoted from `make_plan.py` to `bdstyler/gui/menu_raster.py` (Qt, interface thread).
3. ✅ `bdstyler/bdmv/backend.py`: `BdmvWriter` (Protocol); `bdmv/bdmvkit_writer.py`: `BdmvkitWriter`. No
   `FakeWriter` in `src/`: the tests mock the `bdmvkit` library directly (which also checks what the adapter
   asks of it).
4. ✅ `bdstyler/bdmv/ats.py` (based on `fix_ats.py`, but **streamed**: the spike loaded the whole clip into
   memory). Additions: `encoders/iso.py` (`IsoBackend`, `UdfkitBackend`) and `tasks.py` (progress,
   cancellation, errors).
5. ✅ `ffprobe` analysis (`encoders/ffprobe.py`) and compliance (`bdmv/compliance.py` rather than `core/`: the
   plan uses it); real import of videos in the interface; compliant AC-3 copied. Video copy without
   re-encoding: ✅ experimental (2026-12-04, ARCHITECTURE §9, step 8); DTS copy: ✅ experimental (release 1.3, with
   a lossless sound written as LPCM; one player has played both, QUALIFICATION §5).
6. ✅ Chapter editor and track choice (the interface's "Title" panel).
7. ✅ Compilation pipeline with progress and cancellation, connected to the interface (ARCHITECTURE §9,
   step 5).
8. In-house IG PES (DTS), then **test sessions on a player** to be recorded in `docs/` (under way since
   2026-12-03: QUALIFICATION §5).

## 10. Limits of this spike

* **A single disc**: 1080p 23.976 fps, stereo AC-3, 2 titles, still menus. Not tried: animated or looping
  menus, 12 buttons, thumbnails, PGS subtitles, DTS-HD / TrueHD, 1080i / 720p / PAL, BD-J. (Later, outside this
  spike: PGS subtitles, 1080i at 25 and 29.97, DTS and LPCM tracks kept as they are (experimental, tried on one player), and **720p**, which `bdmvkit` 0.8.0 writes through its lower layer
  — `formats.FORMATS_720`, `Program.video`, `nav.write_program`, `igs.ig_stream(size=…)` — while its `Disc` facade
  and `encode` helpers stay 1080 only; BDStyler drives it from `bdmv/disc_720.py`, experimental and never tried on a
  player. PAL and BD-J remain untried.)
* **A single environment**: Windows 11 ARM64, Python 3.15, one ffmpeg build. To be redone on x64 and with
  Python 3.11 – 3.13 (versions targeted by `pyproject.toml`).
* **Delegated readings of sources**: cdrkit, tsMuxeR, `udfkit`, `oscdimg`, `pycdlib`, `mkudffs` were read by
  browsing agents that quoted the lines; they were not re-read line by line here (BLURAY_MENUS §1). The
  libbluray code was read on the Debian mirror, version **1.5.0**, whereas the ffmpeg binary embeds
  **1.5.1**. The official sources (`code.videolan.org`, anti-bot challenge) were **not** bypassed.
* **No security review** of the two packages (§3).
* **`bdmvkit` is declared `EXPERIMENTAL`** by its author; `plan.py` and `program.py` (its internal program
  model) were not evaluated.
* **No set-top player, no VLC, no execution of the HDMV VM.**

## 11. Artifacts

In the repository: [`spikes/bdmvkit/`](../spikes/bdmvkit/README.md) (archived on 2026-12-04: README,
`validate_pipeline.py`, `make_source_media.py`, `requirements-spike.txt`; the other scripts at
[`2a5010a`][spike-2a5010a]; `big_file_test.py` became the slow test `tests/integration/test_big_files.py`),
this report and, since §12, the production code (`src/bdstyler/bdmv/`, `encoders/iso.py`,
`gui/menu_raster.py`, `tasks.py`, `requirements-disc.txt`).

Outside the repository, unpublished: the files produced on the test machine, in a temporary folder written
`<temp>` below (the hashes make it possible to recognize a copy):

* `<temp>\spike\work\disc2_ats.iso`
  — 605,491,200 bytes, SHA-256 `17052dbc53147322bc343524d23974ed53b3a1e4104e7073c8a791efca83ee6d`
  (+ `.sha256` and `.manifest.json`);
* the disc folder `…\spike\work\disc2_ats\` (604 MB), the plan `…\spike\work\plan2\` and the media
  `…\spike\work\media2\` (743 MB);
* `…\spike\work\ig_compare.png` (original / reconstructed buttons) and `…\spike\work\menu_frame.png`;
* the disc produced by **the package's code in real mode** (H.264 High @ 4.1, §12):
  `<temp>\validate\real\disc.iso`
  — 432,541,696 bytes, SHA-256 `89ac566f69fda8830622c0652e0e939494c8e6cc7b4f197f4c5e01e828c9e460` (folder
  `…\validate\real\disc\`, log `…\validate\real.log`). It is the image to burn, **at your own risk**, for the
  first test session on a player; its content is synthetic (test pattern and sine waves);
* the isolated venv `…\spike\venv\` and the wheels `…\spike\dl\`:

| Wheel | Size | SHA-256 |
| --- | --- | --- |
| `bdmvkit-0.8.0-py3-none-any.whl` | 69,102 bytes | `ebb63a4bbb1df31cc0b299b994cc3246f4ae3cfae952697476d336b170fb22fb` |
| `udfkit-0.2.1-py3-none-any.whl` | 35,226 bytes | `9e607df782da5db7ef110b87434fb08ed78e1e7ef373436c6c240a97de46f205` |

## 12. From the spike to the package: the production pipeline, validated (2026-12-02)

Steps 1 to 4 of §9 were carried out after the user's agreement. The spike's code became:

| Spike | Package | What changes |
| --- | --- | --- |
| `make_plan.py` (`resolve_actions`, `build_plan`) | `bdmv/plan.py`: `compile_project` → `DiscPlan` | **typed** targets (no more `"title:1"` strings), **coded** warnings (`Issue`), blocking errors (`PlanError`), chapter numbers **shifted** if no chapter starts at 0 s, hidden buttons left out, normalized volume name, JSON round trip |
| `make_plan.py` (`render_*`) | `gui/menu_raster.py` | refuses an outdated plan (menu or button changed since compilation); explicit errors instead of `assert` |
| `build_disc.py` | `bdmv/bdmvkit_writer.py`: `BdmvkitWriter` | **audio track rank** found by `ffprobe` (the spike assumed that the *n*-th checked track was the *n*-th audio stream); clips **moved** (`move=True`, no duplicate of tens of GiB); empty output required; progress and cancellation; typed errors; `unsupported()` reports unsupported frame rates and menu sizes before any encoding |
| `fix_ats.py` | `bdmv/ats.py` | **streamed** (the spike loaded the whole clip into memory), constant memory, cancellable, idempotent, with `ats_regressions` for checking |
| `build_disc.py` (ISO) | `encoders/iso.py`: `UdfkitBackend` | SHA-256 manifest written **and read back** (`verify`), refusal to overwrite an existing image, progress/cancellation, settable date (reproducible image) |
| — | `tasks.py` | common contract: `ProgressCallback`, `CancelCheck`, `TaskContext`, `OperationCancelled`, `ToolError` |

`bdmvkit` and `udfkit` are pinned **optional extras** (`pyproject.toml`) verifiable by hashes
(`requirements-disc.txt`); `tests/bdmv/test_packaging.py` keeps the two in agreement and checks that importing
the package loads neither Qt nor these libraries. The tests went from 193 to **349** (3 of them slow,
`--run-slow`).

**Validation by the spike's judges** — [`validate_pipeline.py`](../spikes/bdmvkit/validate_pipeline.py)
replays the sample project on the same media (200 s and 185 s) with **only the package's code**, translates
the plan for `check_semantics.py` with code independent of the adapter, then runs `udfcheck.py` and
libbluray:

| | draft (`--draft`) | real (default) |
| --- | --- | --- |
| Duration of the full pipeline | 41.6 s | 164.8 s |
| `check_semantics` (plan ↔ disc) | **109 / 109** | **109 / 109** |
| `udfcheck` (UDF structures) | 2.50 + metadata, no anomaly | same |
| libbluray, folder **and** ISO | 2 PlayLists (0:03:20, 0:03:05) | same |
| ATS regressions (4 clips) | 0, 0, 0, 0 | 0, 0, 0, 0 |
| Video profile | Constrained Baseline @ 4.1 (not compliant) | **High @ 4.1**, 1920×1080, 23.976 fps |
| Size of the ISO image | 605,491,200 bytes | 432,541,696 bytes |

The disc produced by the package is therefore, on every criterion measured, the spike's — and the default
mode does give H.264 High @ 4.1.

Since 2026-12-04, the four judges are part of the package (`src/bdstyler/diagnostics/`: `bdparse`,
`semantics` with the expectations of a plan, `udfcheck`, `ig_pictures`), still without any code of the
writer; they read back every disc of the integration tests, in the CI, and `validate_pipeline.py` uses
them. Its first run with them (draft encoding, 2026-12-04): 143 checks out of 143, UDF 2.50 without
anomaly, buttons within 2/255 of their PNGs, folder and image opened by libbluray.

**After step 5** (movies encoded by our own call to ffmpeg, with `-progress`, instead of `encode_clip`), the
real validation was replayed on the same media: 109 / 109, UDF 2.50 without anomaly, libbluray opens folder
and image, and **the 24 files of the disc are identical byte for byte** to those of the measurement above
(SHA-256 hashes from the manifest, clips of 224 and 207 MB included). Only the image as a whole differs: the
script dates it with the present time.

**Limits discovered while integrating** (to be handled next):

* `bdmvkit` encodes the menu clips by calling `ffmpeg` *from the PATH* (no path parameter): an "ffmpeg path"
  setting will have to adjust the process's `PATH`.
* `encode_clip` is a blocking call, without fine-grained progress or cancellation: the bar moves per movie,
  and cancellation is only taken into account between two steps. **Solved in step 5**: `BdmvkitWriter`
  builds the same command with `bdmvkit.encode.video_args`, `audio_args` and `fit_filter` and runs it through
  `encoders/ffmpeg.py` (`-progress`, immediate stop); a test compares this command with that of the real
  `encode_clip` of the pinned version. Writing the folder (`Disc.write`) remains blocking: it encodes the
  menus and reads each clip back in full, packet by packet, in Python (`scan_m2ts`): a few seconds on the
  test media, probably several minutes for a long movie (not measured); a cancellation requested during that
  step takes effect at its end.
* The painters of `gui/painting.py` use `QPixmap`: rasterization stays in the interface thread (or will have
  to be moved to `QImage` before going into a worker thread).
* libbluray's title list ignores PlayLists shorter than 180 s: the libbluray playback tests encode a 3 min 05
  movie (`--run-slow`).

**What has not changed**: all the risks of §7 remain. The ATS fix is now integrated but has still **not been
proven on a player**, the IG stream's PES still have **no DTS**, and the HDMV virtual machine has still not
been executed by any tool.

**Subtitles (step 6)**: our PGS streams (`bdmv/pgs.py`) are multiplexed by ffmpeg like `bdmvkit`'s: their
PES have **no DTS either** (same hardware risk as the IG stream). They are read back by
`bdmvkit.pgs.decode`, shown at the right moment by ffmpeg's decoder on the burned clip, and libbluray lists
the track in the PlayList; **no player** has shown them yet. After this step, the reference validation
(`validate_pipeline.py`, disc without subtitles) still passes (109 / 109, UDF, libbluray) with the same 24
files, byte for byte.

**First session on a player (trials reported on 2026-12-03)** — details in
[QUALIFICATION.md](QUALIFICATION.md) §5. On that player: the IG menus are shown and can be navigated despite
their PES without DTS (risk 1), playback is smooth with the fixed ATS (risk 2), and the HDMV virtual machine
has finally been executed (risk 3): title jumps, end of title and Top Menu work; setting tracks from a menu
(D1) and starting chapters 3 and 4 from the Chapters menu (D2) fail. A new defect, absent from §7: a PGS
segment of more than 65,519 bytes gave a PES of length 0 ("unbounded", reserved for video) — ffmpeg writes
it without warning and reads it back without complaint; the player lost the subtitles (C9). Fixed in
`bdmv/pgs.py`; judge `bdmv/pes_check.py`. On disc 2, these subtitles (no. 4 and the following ones) only
appeared as a flash: presumed cause, the lack of DTS. Since disc 3, the PG streams rendered by BDStyler carry
the PTS/DTS of the decoder model (like tsMuxeR); the IG stream's PES still have none (the menus are shown).

[spike-2a5010a]: https://github.com/pprriieeuurr/BDStyler/tree/2a5010a/spikes/bdmvkit
[fix_ats-2a5010a]: https://github.com/pprriieeuurr/BDStyler/blob/2a5010a/spikes/bdmvkit/fix_ats.py
[measure_inproc-2a5010a]: https://github.com/pprriieeuurr/BDStyler/blob/2a5010a/spikes/bdmvkit/measure_inproc.py
