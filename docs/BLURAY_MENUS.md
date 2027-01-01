# Interactive Blu-ray menus: what is verified, what remains to be validated

> Written on 2026-12-02. Purpose: to answer the question "how can interactive Blu-ray menus (IGS stream,
> menu `.m2ts` clip, `index.bdmv`, `MovieObject.bdmv`) be generated cleanly in pure Python or with existing
> libraries?", **separating what was read in sources from what is hypothesis**.
>
> **Update after the spike (same day)**: a complete disc was produced and read back by several independent
> judges; results, measurements and limits are in [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md). The passages
> concerned below are marked "**Spike**".
>
> **Update after the first player sessions (2026-12-03)**: a set-top player, an LG BD350 (reported at
> first as an older Panasonic), has since played qualification discs 1 and 2: the menus are shown and
> navigable despite an IG stream without DTS, playback is smooth with the fixed ATS, and three defects
> were found (subtitles, a stream choice, chapters): see [QUALIFICATION.md](QUALIFICATION.md) §5. The
> statements below that no player was tried date from 2026-12-02.
>
> **Update of 2026-12-06**: the same player drew no button of the menus made by releases 0.4.0 to
> 0.10.0, whose palette defined entry 255 — transparent by definition of the format, which the
> statements below did not know. Fixed in 0.11.0: step 2 of the table of §5, and QUALIFICATION §5.
>
> **Update of 2026-12-11**: a second set-top player, a Panasonic DP-UB150, played in part five discs of the work in
> progress of release 1.3.0 (a 720p disc at 50 images a second, discs at 25 and at 29.97 written as 1080i of whole
> pictures, a deinterlaced source on a disc at 23.976, native 1080i at 25 with the fields kept): each started and its
> movie played with its subtitles, with no delay; **the qualification checklists were not run**. What is said below
> of 720p, of the rates and of real 1080i says what was played and what was not, and everything stays
> experimental ([QUALIFICATION.md](QUALIFICATION.md)).
>
> **Update of 2026-12-22** (issue 13; in release 2.4.0, first in the candidate 2.2.0rc1): a title can have a **pop-up menu**, whose stream, clip
> and place in the PlayLists BDStyler writes itself: the end of §10.4 says what was read about it, what its
> bytes are and what judged them.
>
> **Update of 2026-12-23**: the Panasonic DP-UB150 played a disc whose movie has a pop-up menu. All of it works
> there but the buttons of the chapters, which closed the menu and went nowhere: a set-top player leaves the commands
> of a button at the end of the menu, as at a link to a mark, which libbluray does not. Corrected with a second button
> behind the first (§10.4, "The relays"): the same player reached the chapters with it on 2026-12-25
> ([QUALIFICATION.md](QUALIFICATION.md) §5).

## 0. Short answer

1. **Yes, it can be done in pure Python.** The navigation files are small and their structure is
   documented: `index.bdmv` and `MovieObject.bdmv` take a few dozen lines, the IGS stream
   (`ICS`/`PDS`/`ODS`/`END` segments + RLE) a few hundred. A pure Python library that does exactly that
   **exists**: [`bdmvkit`](https://github.com/kajisho5/bdmvkit) (LGPL-3.0-or-later). It is **very recent**
   (first commits on 2026-10-11, 25 commits, one maintainer, 3 stars) and its contract declares its tools
   `EXPERIMENTAL`. **The spike put it to the test**: a BDStyler project (2 titles, 2 menus, 9 buttons)
   became a complete disc that libbluray 1.5.1 reads, that my independent reader judges consistent with the
   project (109 checks) and whose ISO is read by Windows — see [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md). **No
   test on a set-top player was possible.**
2. **libbluray is not for writing**: its sources only expose parsers, an HDMV virtual machine and decoders.
   It is valuable for **validating** what we produce.
3. **tsMuxeR cannot make menus** (no IG code in its sources) and its repository has been **archived** since
   2025-04-21. It remains useful for muxing titles.
4. **`genisoimage` / `mkisofs` do not produce UDF 2.50** (UDF 1.02 in a "bridge" with Joliet). The
   specification must therefore be corrected on that point (§3). The only open source candidate found that
   advertises "UDF 2.50 with a metadata partition" from a folder is
   [`udfkit`](https://github.com/kajisho5/udfkit) (Apache-2.0, same author, equally young).
   **Spike**: the claim is confirmed by an independent analysis of the UDF structures; the image is read back
   identically by Windows' UDF driver and by libbluray; files over 4 GiB are exact; memory stays constant
   (21 MiB peak for a 6.4 GB image).
5. **Recommendation** (§6), **confirmed by the spike**: isolate all this behind two interfaces
   (`BdmvWriter`, `IsoBackend`) and start from `bdmvkit` + `udfkit`. Two hardware risks nevertheless stand
   out: the **ATS** written by ffmpeg (fixable in ~40 lines of Python, fix validated) and the **timestamps of
   the IG stream** (no DTS: to be fixed with a home-made multiplexer or tested on a player). As long as no
   player has read a disc, promise nothing about hardware compatibility.

## 1. Method and levels of evidence

| Level | Meaning |
| --- | --- |
| **A** | Read in **source code** (cdrkit, tsMuxeR, bdmvkit, udfkit) or an official manual page. |
| **B** | Read in **third-party documentation** (community wiki, Wikipedia, README). |
| **C** | **General knowledge of the format**, not confirmed by a reading here. |
| **D** | **Executed and measured** during the spike (disc produced, read back by libbluray, by Windows and by independent readers). |

Limits encountered:

* The libbluray sources on `code.videolan.org` are protected by Anubis (an anti-bot challenge): **not
  bypassed** (an attempt through the built-in browser was in fact refused by the tool's safeguard, rightly
  so). They were read on Debian's public mirror (`sources.debian.org`, libbluray 1:1.5.0-3) by a browsing
  agent, which quoted the relevant lines.
* **Who read what**: the code of `bdmvkit` (`hdmv.py`, `nav.py`, `igs.py`) and the pages of the community
  wiki were **read directly**. The findings on cdrkit (`udf.c`), tsMuxeR, `udfkit`, `oscdimg`, `pycdlib`,
  `mkudffs` come from **readings delegated** to web browsing agents, which quoted the relevant lines; they
  were **not re-read line by line** here. Versions, dates and star counts are those shown by the pages on
  2026-12-02.
* §2 to 9 were written **before** the spike; the spike then produced and read back a disc (level **D**).
  **No reading on a set-top player** took place: no claim of hardware compatibility is made.

## 2. Anatomy of an interactive HDMV disc

```
BDMV/
├─ index.bdmv            table of "titles": First Playback, Top Menu, titles 1..N
├─ MovieObject.bdmv      movie objects: lists of navigation commands (12 bytes each)
├─ PLAYLIST/00000.mpls   PlayLists: sequences of PlayItems + chapter marks
├─ CLIPINF/00000.clpi    clip info: program, streams, EP_map (access points)
├─ STREAM/00000.m2ts     clips: 192-byte transport packets
├─ AUXDATA/ BDJO/ JAR/ META/   (BD-J, fonts, thumbnails: unused in simple HDMV)
└─ BACKUP/               copies of index, MovieObject, PLAYLIST, CLIPINF
CERTIFICATE/ (+ BACKUP/)
```

Navigation chain of a menu:

```
index.bdmv ─ First Playback ─▶ MovieObject n ─ PLAY_PL ─▶ PlayList (menu clip .m2ts)
                                                              │  contains: background video (+ audio)
                                                              │            + IG stream (buttons)
button activated ─▶ button commands (JUMP_TITLE, JUMP_OBJECT, SET_STREAM…) ─▶ another object / title
```

**Pattern adopted** (that of `bdmvkit/nav.py`, level A): *each menu is itself an interactive BD "title"*.
So "go to menu X" = `JUMP_TITLE` to that title, and the "Menu" button of the remote control points to the
Top Menu object. (Since 2.11.0, on a disc with a button that resumes, BDStyler reaches the menus by
`JUMP_OBJECT` instead, which keeps the suspended movie: `bdmv/resume.py`.) `bdmvkit`'s buttons only execute
jumps and settings (`JUMP_TITLE`, `JUMP_OBJECT`, `SET_STREAM`…); playing a PlayList (`PLAY_PL*`) is started
by a **movie object**, which then chains what
comes next (back to the menu, next title…) — hence one dedicated object per (title, chapter) pair instead of
a `PLAY_PL_PM` in the button. The idea that "the movie object takes over again at the end of the PlayList"
comes from HDMV semantics as I know them (level **C**): to be confirmed by a playback test.

## 3. Checking the claims of the specification

| # | Claim | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | `genisoimage`/`mkisofs` create UDF 2.50 | ❌ **Disproved** | `udf.c` from cdrkit 9:1.1.11-5: min/max read/write revisions `0x102` (UDF 1.02), domain suffix 2.01, `+NSR02`, "UDF bridge" modeled on Joliet, no UDF-only image. **A**. (cdrtools' `mkisofs` was not read.) |
| 2 | tsMuxeR generates `.m2ts`, `.mpls`, `.clpi` | ✅ True | `blurayHelper.cpp` writes `index.bdmv`, `MovieObject.bdmv`, `CLIPINF/*.clpi`, `PLAYLIST/*.mpls`. **A**. |
| 3 | …and handles menus | ❌ No | No IG reader/writer in the list of sources nor in the documentation; `index.bdmv` is a static byte array and object 0 contains a command that plays the main PlayList (automatic playback: *inferred*, not verified). **A**, but the list of sources read was truncated: not exhaustive. |
| 4 | tsMuxeR produces an ISO | ✅ but limited | `.iso` output ⇒ `IsoWriter`, UDF `0x0250`, `NSR03`, metadata partition. But the API has **no folder import**: the ISO is only the output of a mux, an already-made BDMV cannot be packed into it. **A**. |
| 5 | tsMuxeR converts SRT → PGS | ✅ True | `S_TEXT/UTF8` + `font-name`, `font-size`, `font-color`, `bottom-offset`, `font-border`… **A/B**. `text-align` **is not documented** (to be removed from our templates). Fonts: only Linux/macOS paths are documented. |
| 6 | tsMuxeR is maintained | ⚠️ No | Repository `justdan96/tsMuxer` archived read-only on 2025-04-21 ("PROJECT NO LONGER UNDER DEVELOPMENT"). **A**. |
| 7 | `index.bdmv` / `MovieObject.bdmv` through libbluray | ❌ Wrong tool | libbluray = reading (`index_parse.c`, `mobj_parse.c`, `ig_decode.c`…). Useful for **testing**. **B/C**. |
| 8 | A binary generator in Python is realistic | ✅ True | `bdmvkit`: `hdmv.py` (commands, index, MovieObject) and `igs.py` (IGS) are short and readable. **A**. |
| 9 | Three button states (normal / selected / activated) | ✅ True | `igs.py`: three objects per button (`normal`, `selected`, `activated`). **A**. |
| 10 | Jump Title / Jump Menu / Play Chapter / Set Audio / Set Subtitle actions | ✅ Feasible | `bdmvkit`: `title:n`, `menu:id`, `chapter:n:c`, `audio:n`, `subtitle:n\|off`. **A**. |
| 11 | UDF 2.50 required by players | ✅ True (BD-ROM) | BD-ROM: UDF 2.50; BD-R/RE: 2.50 or 2.60. **B** (Wikipedia). |
| 12 | Detect 23.976 / 24 / 25 / 29.97 / 50 / 59.94 fps | ⚠️ Needs nuance | The **encodable** formats are more restricted (see §8); progressive 25 and 29.97 fps go to 1080i. **B/C**. |
| 13 | The disc produced (`bdmvkit` + `udfkit`) is readable | ✅ True, for **software** reading | **Spike, D**: libbluray 1.5.1 (through `ffprobe bluray:`) opens the folder **and** the ISO and lists the PlayLists; the ISO is mounted by Windows (identical SHA-256); 109 semantic checks pass. **No player; the HDMV virtual machine was not executed by any tool.** |
| 14 | The menus can be navigated (buttons → jumps, chapter playback, audio/subtitles) | ❓ **Not proven** | Checked **statically** only (disassembled commands, jump graph consistent with the plan). To be tested with a player that executes HDMV menus. |
| 15 | Number of the "Set" instruction group | ✅ **Settled: 2** | libbluray 1.5.0's `hdmv_insn.h`: `BRANCH = 0`, `CMP = 1`, `SET = 2`; the wiki ("11") is wrong on this point (§10.3). **A**. |
| 16 | libbluray enumerates all the titles of a disc | ⚠️ Needs nuance | The title list that ffmpeg gets from libbluray only keeps PlayLists of at least **180 s** (measured by bisection, by 701 byte mutations and by sweeping durations: **D**). Test titles must last more than 3 minutes; `-playlist N` can read any PlayList, menus included. |

## 4. The tools, as verified

| Tool | Possible role | IG menus | UDF | Remarks |
| --- | --- | --- | --- | --- |
| `ffmpeg` / `ffprobe` | analysis, transcoding, thumbnails, TS mux | ❌ (but accepts a "PGS" stream: see §5) | — | 9.0.2 "full" present on the test machine. **Spike**: this build includes `libbluray` (`--enable-libbluray`): `ffprobe bluray:<folder or .iso>` serves as a **libbluray 1.5.1 oracle**. |
| tsMuxeR 2.7.0 | muxing titles, SRT → PGS, chapters (`--custom-chapters`, `--auto-chapters`), numbers (`--mplsOffset`, `--m2tsOffset`), ISO | ❌ | 2.50 (`0x0250`) but **mux output only** | Archived. Options checked in `docs/USAGE.md`. |
| `genisoimage -udf` | ISO | — | **1.02**, Joliet bridge | Not suitable for BD-ROM. |
| `oscdimg` (Windows ADK) | ISO | — | docs: `-udfver102` only, `-u2` = UDF only | 2.50 undocumented. |
| `mkudffs` (udftools) | UDF file system on a device/image | — | 2.50 by default for BD, **without a metadata partition** | "No support for BDs that need one (except BD-R)". Linux. |
| `pycdlib` | ISO in Python | — | **2.60 only** (`new(udf='2.60')`) | UDF only: not confirmed. |
| `bdmvkit` 0.8.0 | writes MPLS, CLPI, `index.bdmv`, `MovieObject.bdmv`, IGS, PGS; encodes through ffmpeg/x264 | ✅ | — | LGPL-3.0-or-later, **no dependencies**, Python ≥ 3.11. Windows not advertised. **Spike**: works on Windows 11 ARM64 / Python 3.15; its tools are `EXPERIMENTAL` according to its contract; the ATS written by ffmpeg need fixing (§11). |
| `udfkit` 0.2.1 | DVD / Blu-ray ISO image from a folder | — | **2.50 + metadata partition** (**verified**, level D) | Apache-2.0, no dependencies. **Spike**: files > 4 GiB exact, constant memory (21 MiB), reproducible output if `date=` is set. |
| libbluray | reading/validation | reading | reading (through libudfread) | To be used as a **test oracle**. **Spike**: reached through `ffprobe bluray:`; the title list obtained by ffmpeg only enumerates PlayLists of at least **180 s** (measured threshold): plan test titles longer than 3 minutes. |

Ecosystem: `oncemore` (same author, GPL-3.0 Mac application) embeds `bdmvkit` and `udfkit` and checks its
images with libdvdnav/libbluray on every change (advertised).

## 5. Pipeline for generating a menu

| # | Step | Who | Remarks |
| --- | --- | --- | --- |
| 1 | **Rasterize** the background (PNG) and each state of each button (RGBA) | BDStyler (Qt) | `gui/painting.py` already draws these states; the same code for the editor and the compilation (WYSIWYG). |
| 2 | **Quantize** to a palette of **≤ 254 colors + transparent index 0**, shared by all the buttons of the page | BDStyler | Structural constraint of an IG stream: one palette per page, and entry 255 of a palette is transparent by definition: a palette does not define it. `bdmvkit.igs.quantize` does it in pure Python (bit reduction per channel) and keeps up to 255 colors, the last one in entry 255: since release 0.11.0, BDStyler chooses 254 colors beforehand (`bdmv/menu_palette.py`; a set-top player drew no button of a menu whose palette defined entry 255, QUALIFICATION §5). |
| 3 | **RLE-encode** (`ODS` objects), colors in **YCrCb + alpha** | BDStyler / bdmvkit | Palette entry = (index, Y, Cr, Cb, alpha). |
| 4 | **Assemble the segments** `ICS` (page, buttons, neighbors, commands), `PDS`, `ODS`, `END` | BDStyler / bdmvkit | Details in §10. |
| 5 | **Multiplex** background video (still picture or loop) + optional audio + IG stream into a `.m2ts` | ffmpeg + PMT fix | `bdmvkit`'s trick: the IG stream is written as a PGS `.sup`, **muxed by ffmpeg as a PGS stream** (stream type `0x90`), then the PMT is patched to `0x91` (IG) with the CRC recomputed. Level **A**; **reproduced by the spike (D)**: PAT/PMT read back with valid CRCs, IG stream on PID `0x1400`, type `0x91`. |
| 6 | **Generate the `.clpi`** (program, EP_map) | BDStyler / bdmvkit | Requires scanning the clip to find the keyframes. **Spike (D)**: the EP_map written by `bdmvkit` matches the clip's real keyframes. |
| 7 | **Generate the `.mpls`** (PlayItem, still mode, chapter marks) | same | Still menu = "held" PlayItem; animated menu = loop from a loop point (`bdmvkit`: `loop_point`). **Spike (D)**: still menu = 1.001 s clip with `still_mode = 2` (infinite pause). |
| 8 | **Generate `MovieObject.bdmv` and `index.bdmv`** | BDStyler / bdmvkit | Pattern from §2. |
| 9 | **Copy to `BACKUP/`**, create `CERTIFICATE/` | same | `bdmvkit` always writes both copies. |
| 10 | **Pack into a UDF 2.50 ISO** | `IsoBackend` | §7. |

Hard points, whatever the implementation choice (the first two were **observed** by the spike):

* **Timestamps of the IG segments (PTS/DTS)**: `bdmvkit` writes PTS = DTS = 0 in the `.sup` header and
  relies on ffmpeg. The IG PES read back from the `.m2ts` have a **PTS only, no DTS**: the `ICS` carries the
  PTS of the first video frame (126,000 ticks of 90 kHz, i.e. 1.4 s), then each following segment (`PDS`,
  `ODS`…, `END`) adds **1 tick** — 18 segments for the main menu (`ICS`, `PDS`, 15 `ODS`, `END`), 15 for the
  chapter menu. A disc multiplexer puts a DTS on graphics segments according to their decoding time:
  compliance with the decoder model is **not demonstrated**.
  Remedy considered: write the IG stream's PES ourselves (computed PTS/DTS), instead of letting ffmpeg do it.
* **ATS (packet arrival timestamps)**: `ffmpeg -mpegts_m2ts_mode 1` writes into each 4-byte header an ATS that
  bears no relation to time (constant increment of 879,552,550 ticks, modulo 2³⁰, i.e. a "regression" at
  each packet). A software player ignores it; a set-top player uses it to pace its buffers. Validated fix:
  the spike's `fix_ats.py`, since then `bdmv/ats.py` (ATS = PCR interpolated per packet, pure Python) —
  after the fix, ΔATS = ΔPCR and no regression remains.
* **Rate/memory limits of the graphics decoder**, **seamless menu loop**: subjects for **hardware testing**.

## 6. Implementation options and recommendation

| Option | Description | + | − |
| --- | --- | --- | --- |
| **A. `bdmvkit` as a dependency** | adapter that translates our `Project` into `Disc.add_title/add_menu` calls | fast; already tested against libbluray; no transitive dependency | very young, one maintainer; "images per button" menu model (we rasterize); Windows not tested by the author; supply-chain risk to manage |
| **B. Fully native** | write `hdmv`, `index`, `movie_object`, `playlist`, `clipinfo`, `igs`, `m2ts` ourselves | full control; no dependency | amount of work; the subtleties (timing, EP_map) have to be rediscovered |
| **C. tsMuxeR alone** | titles without menus | simple | no menus; archived tool |
| **D. Hybrid** *(recommended)* | **`BdmvWriter` interface** + `bdmvkit` adapter as the first backend; HDMV commands and the "menu = title" pattern **defined on our side**; native rewrite module by module if the audit or the tests call for it | a readable disc quickly, without getting locked in | an abstraction layer to maintain |

**Recommendation: D.** In practice:

1. Keep our **models** as the single source of truth (already the case).
2. Write `bdstyler/bdmv/backend.py`: a `DiscPlan` (titles, chapters in milliseconds, menus already
   rasterized, actions resolved into BD numbers) and the `BdmvWriter.write(plan, out_dir)` interface.
3. First backend: `bdmvkit` (optional extra `pip install bdstyler[bdmvkit]`, version **pinned with a
   hash**). Read its code before adopting it (the core is short) and install it in an **isolated venv**.
4. **Decision criterion** after a spike: does the disc produced play (a) without errors in libbluray
   (`bd_list_titles`, VLC, mpv), (b) with a menu navigable with the mouse/keyboard, (c) on at least one
   set-top player? If not, switch to B for the faulty modules.
5. **Decide nothing about hardware compatibility before point (c).**

**Verdict of the spike (2026-12-02): option D confirmed.** Criterion 4: (a) ✅ libbluray 1.5.1 reads the
folder and the ISO; (b) ❓ menu navigation was **not executed** (no tool available here interprets the HDMV
virtual machine): it was checked **statically** (disassembled commands, jump graph, 109 checks against the
plan); (c) ❌ no player. So we keep D, with three conditions before any promise of compatibility: **fix the
ATS**, **timestamp the IG stream with a DTS**, **play the disc on at least one set-top player**. Details and
figures: [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md).

**Implementation (2026-12-02)**: recommendation D is carried out in the package —
`bdstyler.bdmv.plan` (`DiscPlan`), `bdstyler.bdmv.backend` (`BdmvWriter`), `bdstyler.bdmv.bdmvkit_writer`
(first backend), `bdstyler.bdmv.ats` (built-in ATS fix, **not yet proven on a player**) and
`bdstyler.encoders.iso` (`IsoBackend` / `UdfkitBackend`), with `bdmvkit` and `udfkit` as optional extras
pinned with hashes. Criterion (a) above is checked continuously by an integration test
(`pytest --run-slow`); (b) and (c) remain open.

## 7. ISO image: UDF 2.50

| Option | Verified status | Verdict |
| --- | --- | --- |
| `genisoimage -udf` | UDF 1.02 "bridge" | Last resort, **not BD-ROM compliant**; to be reported to the user. |
| tsMuxeR `.iso` | real UDF 2.50, but no folder import | Only for a **menu-less** disc produced by tsMuxeR. |
| `oscdimg` | UDF 1.02 documented; 2.50 not | Set aside until verified. |
| `mkudffs` | 2.50 without a metadata partition | BD-R only; Linux; privileges. |
| `pycdlib` | 2.60 only | Possible for BD-R/RE; not strictly BD-ROM compliant. |
| **`udfkit`** | "UDF 2.50 + metadata partition", from a folder, `udfkit verify`, deterministic output | **Chosen as the default backend.** Spike (D): compliant structures, image read back by libbluray and by Windows, files > 4 GiB exact, constant memory (measurements below). **Still to do: reading on a player.** |
| ImgBurn (CLI) | not verified here | Fallback option (free of charge, not free software), to be documented for the user. |

**Spike measurements on `udfkit` 0.2.1 (D)** — test disc of 605,491,200 bytes (295,650 sectors of 2,048
bytes; 24 files, 15 folders), image written in 0.74 s:

* **Structures** (independent parser `udfcheck.py`, now `diagnostics/udfcheck.py`): recognition sequence
  `BEA01` / `NSR03` / `TEA01`; anchor points (AVDP) at sectors 256 and 295,649; PVD, IUVD, PD, LVD, USD, TD
  descriptors with valid tags and CRCs; partition 0 read-only from sector 257; **two partition maps, one of
  them a `*UDF Metadata Partition`**; domain `*OSTA UDF Compliant`, declared revision **2.50 (`0x0250`)**;
  consistent integrity descriptor (read and write revisions 2.50, implementation `*udfkit`). No anomaly.
* **Read back by third parties**: libbluray 1.5.1 with libudfread (`ffprobe bluray:disc.iso`); Windows' UDF
  driver (mounting the ISO: **identical SHA-256** for each file).
* **Files > 4 GiB**: two synthetic files of 4,295,090,752 bytes (just above 2³²) and 2,147,484,425 bytes
  (just above 2³¹), read back with exact hashes.
* **Memory and time**: 6.4 GB image in 56 s cold and 5.0 s warm (CLI); **21 MiB peak** measured in the
  process (streamed writing).
* **Reproducibility**: `write_image(..., date=None)` takes the current time (UTC, to the second); with
  `date=` set, the output is deterministic.
* **Manifest**: the CLI (`udfkit bluray SRC IMAGE --label NAME`) writes `IMAGE.sha256` and
  `IMAGE.manifest.json` (unless `--no-manifest`); the `write_image` API **does not write one** (call
  `udfkit.manifest.write_manifest(image, stats["extents"])`). `udfkit verify` needs it: on the spike's ISO,
  "OK, 24 files match the manifest". BDStyler writes these two files itself, byte for byte in the same
  format, from its own read of the image, which reports its progress and can be cancelled
  (`encoders/iso.py`).
* **Volume label**: `A-Z`, `0-9`, `_`, from 1 to 32 characters (checked by `udfkit`): to be normalized on
  BDStyler's side.

Design: `encoders/iso.py` exposes `IsoBackend` (`is_available()`, `build(folder, label, out_iso)`,
`conformance` = "BD-ROM" | "partial" | "not compliant"). The interface shows the compliance of the chosen
backend. **The compiler's default output remains the `BDMV/` folder**, which can be burned with any software.

## 8. Media compliance (implemented in `bdmv/compliance.py`)

> Level **B/C**: table taken from `bdmvkit`'s README and from knowledge of the format; **to be confirmed**
> against the specification before turning it into blocking rules. **Implementation (2026-12-02)**: these
> rules block nothing — a non-compliant stream is *converted* — and add the anamorphic 1440×1080 variant, the
> Main/High profile, level ≤ 4.1, 8-bit 4:2:0 and 40 Mb/s for video; AC-3 at 48 kHz, ≤ 5.1, ≤ 640 kb/s, the
> DTS family (except DTS Express; plain DTS at 48 kHz only, DTS-HD at 48, 96 or 192 kHz) for audio; PGS for
> subtitles. TrueHD and PCM (to be repackaged) are "to convert" **unless the track asks for its original
> sound** (below); E-AC-3 (secondary) is converted whatever is asked. **The 1280×720 row (2026-12-11)** is still not
> confirmed against the specification: what BDStyler writes for it was checked against what the files of a real
> disc declare (the video format 5 and the rate codes 1, 6 and 7 of `bdmvkit`'s table, read back by the
> independent parser of `bdstyler.diagnostics`), and **one player played such a disc in part, at 50 images a second only** (a Panasonic DP-UB150, 2026-12-11: the disc started and the movie played with its subtitles; the checklist has not been run).

| H.264 video (High, level ≤ 4.1) | Frame rates |
| --- | --- |
| 1920×1080 progressive | 23.976, 24 |
| 1920×1080 interlaced | 50i, 59.94i (25p / 29.97p are coded as interlaced there) |
| 1280×720 progressive | 23.976, 24, 50, 59.94 (**experimental**: BDStyler writes 23.976, 50 and 59.94, `bdmvkit` having no 24 at 720; played in part on one player at 50 only) |
| SD 720×480 / 720×576 | 59.94i / 50i |

Audio: AC-3, LPCM, DTS, DTS-HD (HR/MA), TrueHD, E-AC3 (secondary). Subtitles: **PGS** (graphics); text
(SRT) must be converted (tsMuxeR or in-house rendering).

The sound of a title (2026-12-11; the original sound is **experimental: one player only has played a disc made with it**, QUALIFICATION §5).
By default every compliant AC-3 track is copied and any other sound is encoded as AC-3, at 192 kb/s in stereo and
448 kb/s from 6 channels, or at the rate chosen for the disc (192 to 640 kb/s, the maximum of an AC-3 track). A track
that asks for **its original sound** (`TrackSelection.audio_mode = keep`) is written as the Blu-ray format allows,
by `bdmv/audio_chain.py`:

| Source | On the disc | Coding type of the stream (PMT, CLPI, PlayList) |
| --- | --- | --- |
| AC-3 that follows the rules | copied | 0x81 |
| DTS, DTS-ES (48 kHz) | copied | 0x82 |
| DTS-HD High Resolution (48, 96, 192 kHz) | copied | 0x85 |
| DTS-HD Master Audio (48, 96, 192 kHz) | copied | 0x86 |
| TrueHD, Atmos included (48, 96 or 192 kHz; 6 channels at most at 192 kHz) | copied, with an AC-3 core that BDStyler makes, on its PID | 0x83 |
| MLP, FLAC, ALAC, PCM, and a TrueHD on a DVD | LPCM by ffmpeg's `pcm_bluray`: the channels, the rate (48, 96 or 192 kHz) and the depth (16 or 24 bits) of the source | 0x80 |
| everything else (mono, 44.1 kHz, E-AC-3, AAC…) | AC-3, as by default | 0x81 |

* The stream types are those of `bdmvkit`'s tables (`formats.CODECS`), which the independent parser of
  `bdstyler.diagnostics` compares with the plan in the PMT of each clip, the clip information and the PlayList. ffmpeg's
  transport stream marks a DTS track by its channels alone (0x82, 0x85 above 6 channels): `bdmvkit` re-types it to the
  declared type when it writes the disc, and refuses a track that is not the kind declared. **Whether a player
  takes ffmpeg's framing of a DTS-HD stream copied from a Matroska file is unproven**, and ffmpeg cannot write
  DTS-HD at all, so only a DTS core could be tested end to end.
* **TrueHD** is copied bit for bit, but `bdmvkit` does not make such a track, so BDStyler does
  (`bdmv/truehd.py`): a Blu-ray TrueHD has an **AC-3 core** in the same stream. BDStyler encodes it from the TrueHD
  (5.1 for six channels or more, stereo otherwise; 640 kb/s in 5.1 and 192 kb/s in stereo, or the AC-3 bit rate of
  the disc when one is chosen), even when the source has one (that one stays a track of its own), and folds it into
  the PID of the TrueHD before `bdmvkit` writes the disc: PES stream_id 0xFD with extension 0x72 for the TrueHD and 0x76 for the core, PMT stream type 0x83 with the
  HDMV registration, aligned units of 32 packets. The core starts with its TrueHD (the priming of the AC-3 encoder
  is cut), is not completed with silence, and its loudness is not changed; a player or an amplifier that does not
  read TrueHD plays it. Checked with ffmpeg and by reading the files of the disc, **on no player**.
* The attributes of an audio stream hold the format of the channels (stereo or multichannel) and the rate code, **not
  the bit depth**, which is in the header of each LPCM packet. `bdmvkit` declares every stream of one or two channels
  as stereo, so a **mono LPCM track is refused** (it would be declared stereo); 7.1 at 24 bits is refused too
  (ffmpeg 6.1.1's `pcm_bluray` writes wrong samples for it). The channel arrangements, rates and depths that the
  encoder writes exactly were measured on ffmpeg 6.1.1, not taken from the specification; the limits of LPCM that
  BDStyler uses (48, 96 or 192 kHz, 16 or 24 bits, 8 channels, 6 at 192 kHz) are those of the specification **as
  known, to be confirmed**.
* **Not kept, whatever is asked**: E-AC-3 (a secondary format in the table above; a primary track with an AC-3
  base, stream type 0x84, was **not tried**), DTS Express (secondary only), DTS 96/24 and a DTS whose profile is not
  known.
* What a kept track takes of the transport stream (48 Mb/s, of which the picture keeps what is left after the sound
  and the subtitles) is counted from the rates of the specification as known: a DTS core 1.536 Mb/s, DTS-HD High
  Resolution 6 Mb/s, DTS-HD Master Audio **at most 24.5 Mb/s** (a variable rate: an upper bound, 1.5 times the average
  of the file), TrueHD 1.5 times the average of the file or, without one, what its samples take unpacked at 24 bits, at most
  18 Mb/s, plus 1.8 Mb/s for its packing, plus its AC-3 core (up to 0.64 Mb/s), LPCM its slots × rate × depth (5.1 at 48 kHz and 24 bits is 6.9 Mb/s). A copied sound is not completed
  with silence, as an encoded one is.

Interlaced sources (2026-12-10): a source that is itself interlaced (a 1080i camcorder, a television capture) is
**deinterlaced** by the encoding (`bwdif`, one picture out for each picture in, before the picture is scaled or
its rate changed) unless its title asks otherwise (`Title.deinterlace`: `auto`, `off`, `on`, `fields`), and BDStyler
then writes whole pictures: those of a 25 or 29.97 disc are coded as interlaced (`fake-interlaced`) only because the
format allows no other coding at those rates, which `bdmvkit` declares from the frame rate alone (discs at 25 and at
29.97 written so, as 1080i of whole pictures, were played in part on one player, 2026-12-11; so was the deinterlaced
interlaced source of a disc at 23.976; the checklists were not run). **Real 1080i** is
written only on request (`fields`, **experimental**: the *kept* route was played in part on one player at 25, 2026-12-11,
the checklist not run; the *built* route is **not tried on a player yet**; native 1080i at 29.97 neither), by one of two routes that the
analysis of the video tells apart (`bdmv/field_coding.py`). *Kept*: an interlaced 1920×1080 4:2:0 source at the rate of
a 25 or 29.97 disc keeps its fields, in the order of the source. *Built*: a progressive source at exactly twice the
rate of the disc (50 on 25, 59.94 or 60 on 29.97), of any size and colour format, whose pictures really come at that
rate (its average rate agrees with its rate: a variable-rate video is refused), is fitted to the frame at twice the
rate of the disc as whole pictures and then woven two by two (`interlace=scan=tff`, top field first), so that each
picture of the source is one position of the motion. Both get x264 `tff=1:pic-struct=1` or `bff=1:pic-struct=1` in
place of `fake-interlaced=1:pic-struct=1` (the stream is MBAFF, each picture says which field comes first), and the
tables of the disc, which declare 1080i at 25 / 29.97 for every clip (but a copy forced beyond the standard), stay as
`bdmvkit` writes them. Any other title
that asks for it is treated as in the automatic mode. An interlaced video that is **copied** (below, since 1.3.0) goes
through no filter and keeps its fields as the source has them, which is what `fields` asks for: a title of the
`auto`, `off` and `fields` choices copies it, `on` (deinterlace) refuses the copy (a forced copy then stops
the compilation).

On a 1280×720 disc (**experimental**, played in part on one player at 50 only: the disc started and the movie played with its
subtitles, the checklist not run; not tried at 23.976 and 59.94) there is no 1080i and no `fake-interlaced`: the format has
only progressive rates, 23.976, 50 and 59.94, and the clips are coded as whole pictures at every one of them (the key
interval is the rate rounded: 50 at 50, 60 at 59.94). An interlaced source is deinterlaced picture by picture (`bwdif`,
`mode=send_frame`) as on a 1080 disc, so it keeps the cadence of its own pictures: a 25 or 29.97 video goes onto the disc at
50 or 59.94 with each picture shown twice, and it does **not** become 50p or 59.94p. Native fields are refused there, with their
reason; a 1280×720 progressive video at the rate of the disc can be copied (below).

Reaction to a source: a non-compliant video is **transcoded** (bdmvkit's settings: `-c:v libx264
-profile:v high -level 4.1`, `-x264-params bluray-compat=1…`), and a compliant one too, unless its title asks
for a **copy** without re-encoding (`EncodingMode.REMUX`, **experimental**, 2026-12-04; widened in 1.3.0 to the
formats below). The copy has two judges. The analysis (`compliance.check_copy`) keeps a H.264 video that is
one of the rows below **for the disc it goes onto**: the format of the disc (the index declares one for all its
titles: a 720 video on a 1080 disc, or the reverse, is refused, not converted), its rate (the stream's own) and
the picture shape. Then the clip, once made with `-c:v copy`, is judged picture by picture against what x264
does in "bluray-compat" mode — level ≤ 4.1, a NAL HRD of at most 40 Mbit/s with a 30 Mbit buffer, at least 4
slices per picture, at most 4 reference frames, an IDR picture first then a key picture at least every second…
(`bdmv/video_copy.py`, whose docstring lists them all). A refused copy is re-encoded as its title would be
encoded, with a warning that says why, and the chapters of a copy move onto the nearest key picture where a
decoder can start: an IDR picture, or an I picture that opens an open GOP when it carries a recovery point SEI
message and the parameter sets (not tried on a player). When two chapters would share a key picture and some I
pictures lack those sets, and the checks that a forced copy keeps pass (the size, the start on an IDR picture, or on an I picture that a forced copy can make one), the
copy is made a second time with the sets written once ahead of every key picture (also when the checks that a forced
copy skips refuse it, to tell whether forcing would keep it).

What a copy accepts, one row of `bdmv/copy_rules.py` each (the one table that the analysis, the examination of the
clip, the plan, the report of the analysis and the qualification tool read; **none of these numbers comes from the
specification**):

| Disc | Video copied (H.264, High, level ≤ 4.1) | Pixels (SAR) | Declared by `bdmvkit` | On a player |
| --- | --- | --- | --- | --- |
| 1080p | 1920×1080 progressive at 23.976 | 1:1 | video format 6, rate code 1 (`0x61`) | **G1 to G3 passed** on the LG BD350; played well on the Panasonic DP-UB150 (disc of 1.0.0) |
| 1080p | 1440×1080 progressive at 23.976 (anamorphic, shown at 16:9: 1440 × 4/3 = 1920) | 4:3 | `0x61`: the disc stays declared 1080 | not tried yet |
| 1080i | 1920×1080 interlaced at 25 | 1:1 | video format 4, rate code 3 (`0x43`) | not tried yet |
| 1080i | 1920×1080 interlaced at 29.97 | 1:1 | video format 4, rate code 4 (`0x44`) | not tried yet |
| 720p | 1280×720 progressive at 23.976 | 1:1 | video format 5, rate code 1 (`0x51`) | not tried yet |
| 720p | 1280×720 progressive at 50 | 1:1 | video format 5, rate code 6 (`0x56`) | not tried yet |
| 720p | 1280×720 progressive at 59.94 | 1:1 | video format 5, rate code 7 (`0x57`) | not tried yet |

* **Where each number comes from.** *Sizes and rates*: the rows of the first table of this section that `bdmvkit`
  0.8.0 declares (`formats.FORMATS`: 1080p at 23.976, and 1080i at 25 and 29.97 frames a second, which the table above
  calls 50i and 59.94i; `formats.FORMATS_720`: 720p at 23.976, 50 and 59.94). A disc declares the format from its **rate
  alone**, so a 1080 disc at 25 or 29.97 is 1080i, whatever the clip holds, and the clip of a 1440×1080 video is
  declared as a 1080 one: the codes in the table were read back, for each row, from a disc written for real, by the
  independent parser of `bdstyler.diagnostics`. *Pixels*: 1:1 for the formats of the table; 4:3 for the anamorphic
  1440×1080, shown at 1440 × 4/3 across. *Slices ≥ 4, High at level ≤ 4.1, a key picture every `round(rate)`
  pictures, the `pic_struct` of each picture in the interlaced rows*: **measured on the branch's own encode** (what
  `bdmvkit.encode.video_args` and `bdmv/disc_720.py: video_args` make x264 write at that rate, read back from the SPS
  and the slice headers of real clips), not taken from the specification. *At most 4 reference frames*: the decoded
  picture buffer of level 4.1 at 1920×1080 (4 frames; 1440×1080 holds 5 and 1280×720 holds 9 by the same
  arithmetic), kept for every row because x264 itself does not clamp it (`ref=16` with `bluray-compat` still writes
  5): a stricter rule costs a re-encode and a looser one could cost a disc that does not play.
* **Interlaced rows**: the pictures must be frames — MBAFF, or whole pictures flagged interlaced, as x264 writes real
  interlaced video and as `bdmvkit` writes 25 and 29.97 — with `frame_mbs_only_flag` 0 and a `pic_struct` in the
  stream; the field order is not judged. **Field pictures (PAFF)** are refused, with a reason that says "field
  pictures" and counts them: libx264, the encoder that BDStyler uses, writes none, so what they do to the other
  checks could not be measured. A **forced** copy takes them and puts the two fields of each frame in one PES
  packet (`bdmv/field_pairs.py`, since 2.5.2 and 2.6.2): ffmpeg splits the field pair of a transport stream into two
  packets, even when one packet carried both (a Matroska or MP4 file that holds a pair in one block is copied as
  one packet), while a disc has one PES packet a frame (what tsMuxeR writes), and a copy of one field a packet
  may play twice too fast (not what issue 41 reports on an Xbox One, whose copy was not forced). No transport packet is added or moved (the header
  of the second field's packet becomes stuffing of the adaptation field). Two fields are a frame when they have
  the same `frame_num` and opposite parities, and the second is not an IDR picture (§ 7.4.1.2.4); if the DTS of
  the pictures do not then go a whole number of frames at a time, the copy is refused. Tried on streams written
  bit by bit and on field-coded files made for the purpose (ffmpeg 9.0.2), the decoded pictures the same as the
  source's; on no player. The analysis (ffprobe) tells
  interlaced video from progressive by the scan type it reads. Whole progressive pictures coded as interlaced
  (`frame_mbs_only_flag` 0, PsF: what BDStyler itself writes at 25 and 29.97, and some cameras) are read as
  progressive, so for a 1920×1080 H.264 video that ffprobe reads as progressive at 25 or 29.97 the analysis reads
  the stream's parameter sets too and takes such a video as one of the interlaced row
  (`VideoStreamInfo.interlaced_coding`). A project analysed by an earlier version needs **Analyze again**.
* **Left out**: 1080p at **24** (`bdmvkit`'s `Disc.add_title` refuses 24/1 fps: it has no format for it; it would need a
  `(24, 1)` entry declaring video format 6 and rate code 2 — a new row here would be refused before it was written, and a
  test keeps every row to a rate that `bdmvkit` declares); 1440×1080 interlaced; any video of a format other than the
  disc's, or at another rate than the disc's (one exception, below).
* **Beyond the standard** (`copy_rules.OFF_STANDARD_RULES`, experimental, tried on no player): a **forced** copy takes
  1920×1080 progressive at 50 or 59.94 (H.264, Main or High, level ≤ 4.2, 4:2:0 in 8 bits, at a constant rate, at
  40 Mbit/s of video at most on average, not turned by its file) onto a 1080 disc, whatever its rate. Blu-ray has
  no such format: the clip information file, the PlayList and the pop-up
  video of the title declare video format 6 with rate code 6 (`0x66`) or 7 (`0x67`), and `index.bdmv`, the menus and
  the other titles keep the codes of the disc (`bdmv/off_standard.py`: `bdmvkit` has no such entry in
  `formats.FORMATS`, so it is completed while the disc is written, and the codes of the index are written back).
  Exactly 60 has no rate code and is refused.
* **Progressive pictures at 25 and 29.97** (`copy_rules.forced_interlaced_rule`, experimental, tried on no
  player): a **forced** copy also takes 1920×1080 H.264 coded in progressive pictures (`frame_mbs_only_flag` 1,
  as most exports and many cameras write) at 25 or 29.97 onto a 1080 disc at that rate, a DVD (AVCHD) included.
  Blu-ray has no 1080p at these rates: the files of that title declare it 1080p all the same (video format 6,
  rate code 3 or 4, in its clip information and its PlayList; `bdmv/off_standard.py`), while `index.bdmv`, the
  menus and the other titles keep the 1080i of the disc (`bdmvkit` takes the format from the rate), and the
  stream is left as it is. The writer takes this from the clip that it copies: a source whose header the
  analysis could not read, and that turns out to be PsF, is declared 1080i as any PsF. A forced copy skips the
  same checks as usual, and a video that its file says to turn is refused. Declaring 1080i instead (`bdmvkit`'s own codes) was the other choice: nothing has been
  tried on a player, and tools that author such a disc do not agree.
* **Nothing but 1080p at 23.976 has been played by a player**, in a copy. Every other row is **experimental**: it was
  checked on real x264 streams copied onto discs written by the real writer and read back (the pictures of the clip are
  those of the source, the files declare the codes above), never tried on a set-top player.
  (These rows are about copies: a disc at 720p50 or at 25 and 29.97 whose movie is encoded, not copied, was played in
  part on one player on 2026-12-11, as said above.)

## 9. Validation plan

1. **Unit tests** of the binary writers against an **independent reader** written from the documentation (no
   round trip with the code under test).
2. **libbluray**: parse the files produced (sample tools `index_dump`/`mobj_dump`/`mpls_dump`/`clpi_dump`,
   `bd_list_titles`); playback in VLC / mpv.
3. `udfkit verify`, then read the ISO back (`isoinfo`/7-Zip) and mount it.
4. Set-top **player**: at least one, plus a portable/PC player and a console. It is the only real criterion.
5. Test sets: still menu, looping animated menu, 12 buttons, thumbnails, audio/subtitle `SET_STREAM`,
   chapters, back to the menu at the end of a title, "Menu" button of the remote control.

**Status after the spike**: (1) ✅ second independent reader (`bdparse.py`, `udfcheck.py`) and 109 checks
against the plan (`check_semantics.py`); (2) 🟡 libbluray 1.5.1 through `ffprobe bluray:` — opening the folder
and the ISO, enumerating the PlayLists, reading the streams; **no** execution of the menus; (3) ✅
`udfkit verify`, read back by Windows and by libbluray/libudfread; (4) ❌ no player; (5) 🟡 tried: 2 titles, a
still menu with 5 buttons, a menu with 4 buttons, chapters, audio `SET_STREAM`, back to the menu (all
**statically**); **not tried**: looping animated menu, 12 buttons, thumbnails, subtitles, "Menu" button of
the remote control.

**Thumbnails** (since 2.2.0, experimental, **not tried on a player yet**): a button cannot hold the picture of a
video, whose thousands of colours do not fit the 254 of the buttons of a page, and photographs put inside the
objects of the buttons took 2.3 to 2.5 MB of interactive data where a page of twelve plain boxes, with their
borders and labels, takes about 0.15 MB (measured). BDStyler therefore burns the frame in the **background** of
the menu, a full-colour picture that is
encoded as video, at the place of the button among the elements, and makes the area of the thumbnail
**exactly transparent** in the three pictures of the button (alpha 0, so that the palette is not touched): the
player shows the background through the hole, and the disc keeps the sizes of a page of plain boxes. A frame is
a **compressed** picture of the video (the video of the menu is encoded at a rate of its own), its colours are
**shifted** by the matrix of the menu encoder (see
[Compatibility and limits](advanced-guide/10-compatibility-and-limits.md)), and what the player does
with a button whose area is transparent (its highlight, the selected state) is the open question that only a
player can answer.

## 10. Appendix: binary reference as found

> The values come from `bdmvkit`'s code (`hdmv.py`, `igs.py`) — which claims to match libbluray —
> cross-checked with the community wiki. **Spike (D)**: they were then **read back on the disc produced** by
> a second parser (the spike's `bdparse.py`, now `diagnostics/bdparse.py`), written from the documentation
> without reusing `bdmvkit`'s code; the fields "not found" in the first version are filled in below.
> Integers are **big-endian**.

### 10.1 `index.bdmv`

| Bytes | Contents |
| --- | --- |
| 0 – 3 | `"INDX"` |
| 4 – 7 | version, 4 ASCII characters: `"0200"` (found) |
| 8 – 11 | `indexes_start` = 40 + size of `AppInfoBDMV` (= 78) |
| 12 – 15 | `extension_data_start` = 0 (absent) |
| 16 – 39 | reserved (24 bytes) |
| 40 – … | **AppInfoBDMV**: length `u32` = 34; 1 byte of flags (0 with `bdmvkit`); `video_format << 4 \| frame_rate` (found: `0x61` = 1080p, 23.976 fps); 32 bytes of user data |
| 78 – … | **Indexes**: length `u32`; **First Playback** (12 bytes); **Top Menu** (12 bytes); `number_of_titles` `u16`; **titles** (12 bytes each) |

Index entry (12 bytes): `u32` = `object_type << 30` (1 = HDMV; the "title" row adds `access_type << 28` to
it, 0 = access allowed); `u16` = `playback_type << 14` (0 movie, 1 interactive); `u16` `id_ref` (movie
object number); `u32` reserved = 0. **No reserved field** between `number_of_titles` and the first title
(contrary to what one might assume). **Found on the spike's disc (D)**: 156 bytes = 78 + 4 + 12 + 12 + 2 +
4 × 12; First Playback → object 4, Top Menu → object 5; titles 1 and 2 = movies (objects 0 and 1), titles 3
and 4 = menus (objects 2 and 3, interactive `playback_type`); length fields and file size consistent.

### 10.2 `MovieObject.bdmv`

`"MOBJ"` + version (4 bytes, found: `"0200"`) + `extension_data_start` `u32` (= 0) + 28 reserved bytes
(40-byte header); then length `u32`; reserved `u32` = 0; `number_of_mobjs` `u16`; per object: **flags
`u16`** (bit 15 = `resume_intention_flag`, the only bit set by `bdmvkit`: flags found = `0x8000` on the 9
objects of the test disc; `menu_call_mask` and `title_search_mask` are the next two bits according to the
structure of the format — level **C** — and are 0: the "Menu" button and title search are not masked);
`number_of_navigation_commands` `u16`; 12-byte commands. Since 2.11.0, on a disc with a button that resumes,
BDStyler keeps `resume_intention_flag` on the objects that play a movie only (`bdmv/resume.py`).

### 10.3 HDMV navigation command (12 bytes = `insn` 4 bytes + `dst` 4 bytes + `src` 4 bytes)

```
byte 0: op_cnt (3 bits) | grp (2) | sub_grp (3)
byte 1: imm_op1 (1) | imm_op2 (1) | reserved (2) | branch_opt (4)
byte 2: reserved (4) | cmp_opt (4)
byte 3: reserved (3) | set_opt (5)
```

| grp | sub_grp | Option | Commands |
| --- | --- | --- | --- |
| 0 Branch | 0 Goto | `branch_opt` | 0 NOP, 1 GOTO, 2 BREAK |
| 0 Branch | 1 Jump | `branch_opt` | 0 JUMP_OBJECT, 1 JUMP_TITLE, 2 CALL_OBJECT, 3 CALL_TITLE, 4 RESUME |
| 0 Branch | 2 Play | `branch_opt` | 0 PLAY_PL, 1 PLAY_PL_PI, 2 PLAY_PL_PM, 3 TERMINATE_PL, 4 LINK_PI, 5 LINK_MK |
| 1 Compare | — | `cmp_opt` | 1 BC, 2 EQ, 3 NE, 4 GE, 5 GT, 6 LE, 7 LT (the **next** command is only executed if true) |
| **2** Set | 0 Set | `set_opt` | 1 MOVE, 2 SWAP, 3 ADD, 4 SUB, 5 MUL, 6 DIV, 7 MOD, 8 RND, 9 AND, 10 OR, 11 XOR, 12 BITSET, 13 BITCLR, 14 SHL, 15 SHR |
| **2** Set | 1 SetSystem | `set_opt` | 1 SET_STREAM, 2 SET_NV_TIMER, 3 SET_BUTTON_PAGE, 4 ENABLE_BUTTON, 5 DISABLE_BUTTON, 6 SET_SEC_STREAM, 7 POPUP_OFF, 8 STILL_ON, 9 STILL_OFF |

> ✅ **Discrepancy settled**: the community wiki's `NavigationCommand` page gives the Set group as `11`;
> `bdmvkit` encodes MOVE/ADD/SET_STREAM as `0x50…`/`0x51…`, i.e. group **2**. The libbluray 1.5.0 sources
> (`hdmv_insn.h`, Debian 1:1.5.0-3) define `BRANCH = 0`, `CMP = 1`, `SET = 2`: **2 is correct, the wiki is
> wrong on this point** (level **A**).

Encodings found (bytes 0-3, then `dst`, `src`):

| Command | Bytes 0–3 | dst | src |
| --- | --- | --- | --- |
| `PLAY_PL n` | `22 80 00 00` | n | 0 |
| `PLAY_PL_PM pl, mark` (0-based mark) | `42 C2 00 00` | pl | mark |
| `JUMP_TITLE n` (0 = Top Menu) | `21 81 00 00` | n | 0 |
| `JUMP_OBJECT n` | `21 80 00 00` | n | 0 |
| `RESUME` | `01 04 00 00` | 0 | 0 |
| `GOTO pc` | `20 81 00 00` | pc | 0 |
| `MOVE reg, value` | `50 40 00 01` | reg | value |
| `SET_BUTTON_PAGE` (button b) | `51 C0 00 03` | `0x80000000 \| b` | 0 |
| `ENABLE_BUTTON` (button b) | `31 80 00 04` | b | 0 |
| `POPUP_OFF` | `11 00 00 07` | 0 | 0 |
| `LINK_MK mark` (0-based mark of the PlayList that plays) | `22 85 00 00` | mark | 0 |
| `GE PSR n, value` (`LT`: `48 40 07 00`) | `48 40 04 00` | `0x80000000 \| n` | value |
| `SET_STREAM` | `51 C0 00 01` | see below | 0 |

`SET_STREAM`, `dst` operand according to `bdmvkit` (`hdmv.set_streams`): audio = `0x80000000 | (n << 16)`;
PG subtitles = `0xC000 | n` (bit 15 "valid", bit 14 "displayed", n = number); "subtitles off" = **PG field
at 0** (no bit set).

**Semantics in libbluray 1.5.0** (function `_set_stream` of `hdmv_vm.c`, Debian 1:1.5.0-3; level **A** —
code read, **not executed**):

* bit 31 of `dst`: "audio valid"; number = bits 16 to 27;
* bit 15: "PG/TextST valid"; number = bits 0 to 11, written to PSR2;
* bit 14: subtitle display flag, copied to bit 31 of PSR2 **unconditionally** — whether bit 15 is set or
  not;
* on the `src` side: bit 31 = IG stream (bits 16 to 23), bit 15 = angle number (bits 0 to 7); secondary
  streams have their own command (`SET_SEC_STREAM`).

Consequences:

1. `bdmvkit`'s "off" encoding **works in libbluray**: the stream number is not changed, but the display flag
   goes to 0;
2. an **audio-only** `SET_STREAM` (bit 14 absent) **also turns off the subtitle display**: a side effect to
   keep in mind for the "Choose audio track" action;
3. a set-top player may interpret these bits differently (level **C**): we will set bits 15 and 14
   explicitly according to the intent and validate the chosen encoding on hardware.

Rule for `BdmvWriter`: a "Choose audio track" action must **also** carry the desired subtitle state (number
+ display), never a field left at 0 by default. **Implementation (step 6)**: `bdmvkit` cannot write "keep
the current subtitles"; the plan therefore warns (`action.audio_clears_subtitles`) as soon as a button
chooses the audio without specifying the subtitles, on a disc that has some.

**The subtitle choice kept (release 0.16.0).** `bdmvkit` starts every title with the title's own "at
start" subtitles: a choice made in a menu is lost as soon as a title starts. BDStyler completes its
commands (`bdmv/stream_memory.py`, named `subtitle_memory.py` until 0.17.0, which replaces two methods of
`bdmvkit.nav.Navigation` while a disc is written; the library is left as it is):

* a button that chooses subtitles also runs `MOVE GPR[100], n` right after its `SET_STREAM` (`n` = the
  track, `0x1000` = subtitles off; no byte of it is `0xFF`: with `0xFFFF`, ffmpeg, which does not know IG,
  took the menu's IG stream for MPEG audio);
* the object of each title with subtitles, after its own "at start" setting and before `PLAY_PL`
  (`PLAY_PL_PM` for a chapter), runs one pair per choice that a button of the disc makes and that the title
  can show: `IF GPR[100] == n` then `SET_STREAM` (track `n` shown, or off).

General registers are zero when the disc is loaded (`bdmvkit` uses `GPR[1]` to `GPR[7]`, and from `GPR[8]`
up for shuffled playlists, which BDStyler does not write): until a button chooses, each title starts with
its own subtitles. The audio track was left to the player's own register until 0.17.1 (below).

**Not a number alone (release 0.16.1).** The LG BD350 of [QUALIFICATION §5](QUALIFICATION.md#5-results)
turned the subtitles on or off as `SET_STREAM` asked, but not to its track number, set in the menu or by the
title's object just before `PLAY_PL`: it showed the first PG stream of the STN table. So for a track other
than the first one, chosen or shown "at start", the title plays a **copy of its PlayList** whose STN table
lists that track first, and asks for track 1:

* the copies are numbered after the PlayLists of `bdmvkit`, written in `PLAYLIST/` and in
  `BACKUP/PLAYLIST/`; each one is the PlayList with the PG records of its STN tables in another order (same
  size, clip, times, marks and audio), one per order that a title of the disc needs;
* the object of such a title first branches on what is kept (`IF GPR[100] == n` then `GOTO`; likewise for
  "off", and for a link that chose the streams), each branch setting the track (1, or off), playing its
  PlayList and going to the end of the object; without a branch taken, the title's own subtitles;
* the player's subtitle key still goes through all the tracks, the chosen one first;
* libbluray lists such a copy as a title of its own (it compares the stream tables), which VLC's list of
  titles shows too; the menus are not concerned;
* a title that only ever shows its first track keeps the commands above, and its PlayList alone: a disc
  that chooses nothing but first tracks is written as before.

Checked by the judge `diagnostics/semantics.py`, which runs the commands and judges the track by its number
and by the first track listed. On 2026-12-08, that player showed the track chosen from a menu with such a
copy ([QUALIFICATION §5](QUALIFICATION.md#5-results), trial disc ESSAI_ST).

**The audio track too (release 0.17.1).** The same player played the first audio stream of the STN table
whatever number a `SET_STREAM` had asked for, in the menu or just before `PLAY_PL`
([QUALIFICATION §5](QUALIFICATION.md#5-results), trial disc ESSAI_AU). On a disc where a button chooses an
audio track after the first one that a title has, BDStyler keeps that choice the same way:

* a button that chooses audio track `n` also runs `MOVE GPR[102], n` (`GPR[101]` receives the `MOVE` that
  changes nothing, reached by the jumps of an object that has no command after its playback);
* the object of each title with that track branches on `GPR[102]` before anything else: `SET_STREAM` audio
  track 1, then the commands of its subtitles, playing a copy of its PlayList whose STN table lists audio
  track `n` first (and the subtitle track chosen first). The audio track is asked for before the subtitles:
  a `SET_STREAM` that only sets the audio turns the subtitle display off (above);
* if a button chooses the first audio track too, the object asks for it again before the branches (the
  player's audio key may have changed it);
* a title without the track chosen plays its PlayList as it is, with its first track; a disc whose buttons
  choose no audio track after the first is written as before, and so are the titles with one audio track;
* on a disc whose pop-up menus choose an audio track (since release 2.4.0), every title with two or more asks for its
  first one when it is the one chosen, whichever others it has, and when it does not have the one chosen: a
  pop-up menu names a track by its place in the PlayList that plays, where the first one may be the second, and
  the player keeps that number (§10.4).

Seen to work on that player (2026-12-08, [QUALIFICATION §5](QUALIFICATION.md#5-results), trial disc
ESSAI_VOIX): the audio and subtitle tracks chosen held from one title to the next, and at a chapter.

**Forced subtitles: what BDStyler writes and what is not known (release 1.5.0, EXPERIMENTAL).** A subtitle
track marked as forced (`SubtitleTrack.forced`: set from a stream that the video says is forced, or from a
`forced` word in the name of a subtitle file) is written with the **forced flag of the PCS composition object**:
an object is 8 bytes of a composition segment, its identifier (2), its window (1), **its flags (1: `0x80` cropped,
`0x40` forced)**, then its x and y; BDStyler writes `0x40` there for the one object of every composition that
shows a picture, and nothing for the clearings and the opening, which have no object. A track that is not forced
has the byte at 0, as it always had; a PGS track copied from a video keeps the flags of its own objects, whatever
the project says. Judged by ffmpeg's `pgssub` decoder, whose option `forced_subs_only` shows only the flagged
objects (level **D**: measured on streams of the writer, a flagged stream is shown and the same stream without
the flag is not, `tests/bdmv/test_pgs_forced.py`), and by a reader of the compositions, in the tests, that shares no
code with the writer.

*What the navigation does with it: nothing, and that is the open point.* The forced flag changes no command.
Read in `bdmvkit` (`hdmv.set_subtitles`, `nav.py: _start`) and in `bdmv/stream_memory.py`:

* a title with subtitle tracks starts with one `SET_STREAM` of the PG field, `0xC000 | n` when track `n` is
  the title's **At start** track (bit 15, the number is valid, and bit 14, it is shown), and `0` when no track is: the
  number is not written and the display flag is cleared (above, level **A** in libbluray 1.5.0). A title without
  subtitle tracks has none. The button action `subtitle:off` writes the same `0`, and the register of the
  choice kept (`GPR[100]`) holds `0x1000` for "off";
* a track other than the first one that a title shows at start or that a button chose is listed **first** in the
  STN table of a copy of the PlayList and asked for as track 1 (the LG BD350 showed the first PG stream of the
  table whatever number it was asked for);
* no command selects a forced track, or shows one, while the subtitles are off.

So a forced track is shown with the subtitles off **only if the player itself keeps showing forced objects of the
PG stream that stays selected**, and **BDStyler does not choose which stream that is**: with the number untouched,
it is whatever the player had (a copy of the PlayList that lists a forced track first is made only for a track
that is chosen at start or by a button). **Not known, and not tried**: whether any player shows an object
flagged forced while the display flag of PSR2 is off, for which stream, and whether it does so for a flagged
stream that is not the selected one. **What was found out**: the
libbluray 1.3.4 shared library of the development machine contains the trace messages
`_render_pg(): forced_on_flag not implemented` and `_render_textst(): forced_on_flag: not implemented`
(level **B**: text found in a binary with `strings`, not the source, and the behavior was not run), which suggests
that its own overlay gives the flag no special treatment; **nothing was run with VLC or with ffmpeg's `bluray:`
protocol**, so nothing is known of how they treat it. Nothing of it was played on a player: the flag is labelled
EXPERIMENTAL everywhere, and a player's sheet is to say what it does with a forced track, with the subtitles on and
with them off.

### 10.4 IG stream (`igs.py`)

Segments: `ICS` = `0x18`, `PDS` = `0x14`, `ODS` = `0x15`, `END` = `0x80`. In a `.sup` file each segment is
preceded by `"PG"` + PTS (4 bytes) + DTS (4 bytes) + type (1 byte) + size (2 bytes); in the final `.m2ts`
they are carried by PES (stream type `0x91`).

```
ICS : width u16 | height u16 | frame_rate<<4 u8 | composition_number u16 | composition_state u8 (0x80 = epoch start)
      sequence_descriptor u8 (0xC0 = first+last) | length u24
      ── interactive composition ──
      u8: bit 7 stream_model (0 = multiplexed, 1 = preloaded) | bit 6 user_interface_model (1 = pop-up)
      composition_timeout_pts (5 bytes) | selection_timeout_pts (5 bytes)   [present if stream_model = 0]
      user_timeout_duration u24 | number_of_pages u8
      ── page ──
      page_id u8 | page_version u8 | UO_mask_table (8 bytes)
      in effects (2 bytes) | out effects (2 bytes)
      animation_frame_rate_code u8 | default_selected_button_id_ref u16 (0xFFFF = follows the player)
      default_activated_button_id_ref u16 (0xFFFF = none) | palette_id_ref u8 | number_of_BOGs u8
      ── BOG (one per button with bdmvkit) ──
      default_valid_button_id_ref u16 | number_of_buttons u8
      ── button ──
      button_id u16 | button_numeric_select_value u16 | auto_action_flag (bit 7 of a byte) | x u16 | y u16
      neighbors: up u16, down u16, left u16, right u16
      normal state   : start object u16, end object u16, flags u8        (0xFFFF = no object)
      selected state : sound_id u8 (0xFF = none), start object u16, end object u16, flags u8
      activated state: sound_id u8 (0xFF = none), start object u16, end object u16
      number_of_navigation_commands u16 | commands (12 bytes each)
PDS : palette_id u8 | version u8 | 5-byte entries: index, Y, Cr, Cb, alpha  (entry 0 = 16,128,128 transparent)
ODS : object_id u16 | version u8 | flags u8 (0x80 first fragment, 0x40 last)
      1st fragment: length u24 (= RLE size + 4) | width u16 | height u16 | RLE data
END : segment 0x80 of length 0
```

Three objects per button (`id = 3 × rank + {0 normal, 1 selected, 2 activated}`), all in the **same
palette**. Objects longer than a segment are fragmented. Buttons must fit **inside the frame** and have
unique identifiers (checks by `bdmvkit`; taken over by `models/validation.py`).

**Found on the spike's disc (D)**: IG stream on PID `0x1400` (type `0x91` after the PMT fix); `ICS` of
1920 × 1080, `composition_state` = epoch start, `stream_model` = multiplexed, `user_interface_model` =
"always on" (bit 6 at 0), the three timeouts (`composition_timeout_pts`, `selection_timeout_pts`,
`user_timeout_duration`) at 0 (no scheduled end, according to the specification: level **C**); one page,
`default_selected` = button 0, `default_activated` = `0xFFFF`; **one palette of 226 entries** (index 0 to
225) per menu; `ODS` objects of **560 × 100** in a single fragment (15 for the main menu, 12 for the chapter
menu), 65 to 83 colors used per object, exact RLE decoding (correct pixel count). In the PES: **PTS only, no
DTS**; `ICS` at the PTS of the first video frame (126,000), then +1 tick per segment (`PDS` 126,001, …,
`END` 126,017) — see §5 and §11. Image fidelity: after decoding (BT.709) and comparison with the source
PNGs, maximum error of **8/255** per channel (`ig_reconstruct.py`).

**The pop-up menu of a title: the same stream, preloaded (release 2.4.0, EXPERIMENTAL).** It is an IG stream
alone in a clip of its own, which the PlayList of the movie names in a *sub-path*. The player reads that clip
whole before the movie starts (*out of mux*), and shows the menu when the pop-up key is pressed. BDStyler
writes the stream (`bdmv/popup_stream.py`), the clip and its place in the PlayLists (`bdmv/popup_clip.py`)
and the commands of the buttons (`bdmv/popup.py`) itself, the same way on a 1080 disc and on a 720p one. What
was read first (on 2026-12-22, by web browsing agents; the code of `bdmvkit` directly):

* **a pop-up menu is preloaded**: the white paper of the Blu-ray Disc Association (March 2005, p. 19 and 25)
  and its GEM definition (p. 26) know no other (level **B**), and a composition whose `stream_model` is 0 has
  its `user_interface_model` at 0 too (manual of IG Editor, p. 37, **B**). `bdmvkit` 0.8.0 multiplexes its
  pop-up menu once, at the start of the clip of the movie, and writes the byte `0x40`, which that rule
  excludes (`igs.py`, `disc.py`, **A**). Such a menu is only met by a movie played from its start, not from a
  chapter. BDStyler does not use it;
* **the sub-path** of a menu is of type 3; the clip that it plays is of application type 5 and has no EP map
  (patent US 7,978,955 B2, **B**; the free program DiscCraft writes the same, aligned on a disc of Adobe
  Encore, **A**). The entry of the stream in the STN table is of type 2 and gives the numbers of the sub-path
  and of the clip in it (community wiki, **B**; `mpls_parse.c` of libbluray, **A**);
* **libbluray** (1.5.0, `bluray.c`, **A**) finds that entry, loads the clip whole when it opens the PlayList,
  and does not read it again while the movie plays. It looks neither at the type of the sub-path nor at the
  application type: a disc that plays there proves nothing of these two;
* **`LINK_MK`, `LINK_PI` and `POPUP_OFF` only run in a button**, and `PLAY_PL` and its variants are refused
  there (`hdmv_vm.c`, **A**): a chapter of the movie that plays needs no movie object;
* **a button is left at any of the three, and at a `SET_BUTTON_PAGE`** (read on 2026-12-23, after the trial on a
  player): what follows in its commands is not run. This is said by the guide of Scenarist BD, the authoring program
  of the studios (Sonic Solutions, 2009, appendix C, **B**) and by a patent application of Sony (US 2008/0134097 A1,
  **B**). libbluray goes on (`hdmv_vm.c`, **A**): it only notes the event, and runs both a `POPUP_OFF` and the
  `LINK_MK` that comes after it. Enabling another button of the same BOG does not end the commands: that button is
  selected in place of the first, which goes on;
* **the size and the rate of the composition are those of the video**, and two buttons of different BOGs
  **may not overlap** (IG Editor, p. 36, 49 and 50, **B**). Users of another program tell of set-top players
  that showed no menu, or a distorted one, over a video of another size (VideoHelp, **B**).

*The stream.* Its segments are those above, in the order `ICS`, `PDS`, one or more `ODS` for each object,
`END`, each in a PES packet of its own. What differs from the stream of a menu, as `bdmvkit` writes it:

| | Menu of the disc | Pop-up menu |
| --- | --- | --- |
| byte of the two models | `0x00`: multiplexed, always on | `0xC0`: preloaded, pop-up |
| `composition_timeout_pts`, `selection_timeout_pts` | 10 bytes at 0 | absent |
| `user_timeout_duration` | 0 | 0: the menu stays until a button or the key closes it |
| BOGs | one per button | one per button, which holds its *relay* too if it goes to a chapter, then one per *part*; 255 at most, their count being one byte |
| `button_numeric_select_value` | 1, 2, 3… | 1, 2, 3… for the buttons, `0xFFFF` for the parts and the relays |
| `auto_action_flag` | 0 | 1 for the relays, 0 for all the others |
| PTS and DTS | see §5 | those of the decoder model, below |

*The parts.* A player draws nothing of an IG stream but its buttons, and a pop-up menu has no other
background than the movie. What it shows besides its buttons — the bar, the captions, the pictures — is
therefore cut into rectangles that go around them (`parts_around`): each is a BOG of one button, with the
same object in its three states and no command, that no arrow leads to; its own arrows go back to the default
button, for a software player lets the mouse select it. A place less than 8 pixels wide or high stays empty,
and a part ends where more than 16 rows hold nothing. The pictures of a button hold what the menu shows
behind it. Everything shares palette 0: 254 colors, and the entry 0, transparent (the entry 255 stays unused,
§5).

*The relays.* The button of a chapter has two things to do, go to the mark and close the menu, and a set-top player
leaves its commands at the first of them, whichever it is. A second button in its BOG does the other one (`Program`):
it has the same place and the same objects, no number, and its `auto_action_flag`, so that it runs as soon as it is
selected; its number comes after those of the parts. Its arrows lead where those of the button do, or to itself: a
neighbor is a button of another BOG, or the one that the arrow leaves (IG Editor, p. 49 and 50, **B**). The button
enables it, which selects it, then goes to the mark; the relay enables the button again, for the BOG to be as it was
when the menu opens next, then closes the menu. The guide of Scenarist closes a menu after a link to a chapter in this
way (appendix E, "How to link to a chapter and then close the menu"; it advises the same pictures, so that the button
does not seem to go away), and the patent application of Sony has the same chain, the first button enabled again
included (figures 28 to 31).

libbluray comes to the relay too, but not always. It runs the commands of a button when it next reads the disc, and
takes the keys and the mouse until then: if another button has been selected meanwhile — an arrow after OK while the
movie is paused, the pointer that goes on over the panel —, enabling the relay does not select it, it never runs, and
the menu stays over the chapter, without that button (**D**, VLC 3.0.24). But libbluray does not stop at the link
either. The button of a chapter therefore has, after its link, the two commands of its relay: they close the menu
there, and a set-top player never comes to them.

*The times*, in 90 kHz: the composition and the palette are decoded first, then the objects one after the
other at 8,000,000 pixels a second, then the plane is cleared and drawn at 16,000,000 (the rates that
DiscCraft takes too, **A**).

**Found on a test disc (D)**, made as the pop-up menus were being written (its composition by the version of
2026-12-23, with the relays) from a movie with two sound tracks, three subtitle tracks and four chapters: 12 buttons,
4 relays and 21 parts, 6 PlayLists (its own, 00001, and the five copies that list a chosen track first, §10.3) and 6
clips, 00006 to 00011.

*The clip*, `00006.m2ts`: 92,160 bytes, 480 packets, a whole number of aligned units of 32 packets. One
packet arrives every 1000 ticks of the 27 MHz clock (40.6 Mbit/s).

| Packets | PID | Content |
| --- | --- | --- |
| the first four | `0x0000`, `0x0100`, `0x001F`, `0x1001` | PAT (program 0: the SIT, program 1: the PMT); PMT (descriptors `05` "HDMV" and `88`, PCR on `0x1001`, one stream of type `0x91`); SIT; PCR |
| the next ones | `0x1400` | the IG stream: 60 PES packets, `stream_id` `0xBD`, each with its PTS, and its DTS when it is another; between two segments, a PCR once 100 packets have gone without one, the tables again after 2000 |
| the last ones | the tables, `0x1001`, `0x1FFF` | the tables and the PCR again, then 12 null packets, which fill the last unit |

The `ICS` comes first: PTS 133,508 (twice 66,754, the time at which the movie starts, `IN_time` of its
PlayItem in 45 kHz), DTS 108,193. The first object (201 × 60) has 108,193 and 108,329, the `END` 117,299. The
last packet arrives 0.1 s before the first decoding. The byte 810 of the file, counted from 0, is that of the
two models, `C0`: those who edit the menus of discs change it to turn an ordinary menu into a pop-up one
(Doom9, **B**).

```
ICS : 07 80 04 38 10 | 00 00 80 | c0 00 07 e4     1920 × 1080, 23.976; composition 0, epoch start; 2020 bytes
      c0 | 00 00 00 | 01                          preloaded, pop-up; no user time-out; 1 page
      00 00 | 00 (8 times) | 00 00 | 00 00        page 0, version 0; no mask; no effect in or out
      00 | 00 00 | ff ff | 00 | 21                no animation; default button 0; palette 0; 33 BOGs
      00 00 01 | 00 00 | 00 01 | 00               BOG of button 0, alone in it; number 1; no auto action
      01 76 02 cc | 00 0a 00 02 00 00 00 01       at (374, 716); up 10, down 2, left 0 (itself), right 1
      00 00 00 00 00 | ff 00 01 00 01 00 | ff 00 02 00 02      objects 0, 1 and 2; no sound
      …
      00 08 02                                    BOG of button 8, the chapter 3, and of its relay
      00 08 | 00 09 | 00 | 02 26 03 60 …          button 8: number 9; no auto action; at (550, 864)
      00 23 | ff ff | 80 | 02 26 03 60 …          button 35: no number; auto action; at the same place
```

*Its clip information*, `00006.clpi`, 296 bytes (the same in `BACKUP`): `Clip_stream_type` 1,
**`application_type` 5**, 6,000,000 bytes a second, 480 packets; one ATC sequence and one STC sequence, of
PCR `0x1001`, from 66,754 to 111,754 (45 kHz: the clip says that it lasts a second); one program, one stream
`0x1400`, of coding type `0x91`, language `und`; **a CPI of length 0** (no EP map), no clip mark, no
extension.

*The PlayList* of the movie, `00001.mpls`. In the STN table of each PlayItem, `number_of_IG` is 1, and the
entry follows those of the video, of the sound and of the subtitles: `09 02 00 00 14 00 00 00 00 00` (type 2,
sub-path 0, clip 0 of it, PID `0x1400`), then its attributes, `05 91 75 6e 64 00`. After the PlayItems, one
SubPath:

```
00 00 00 24 | 00 | 03 | 00 00 | 00 | 01           36 bytes; type 3; not repeated; one SubPlayItem
00 1c | "00006" "M2TS" | 00 00 00 02              28 bytes; the clip; connection condition 1, a single clip
00 | 00 01 04 c2 | 00 01 b4 8a                    STC 0; IN 66,754; OUT 111,754
00 00 | 00 00 00 00                               PlayItem 0, time 0: not used by a sub-path of this type
```

*What the buttons run* (§10.3 for the encodings):

| Button | Commands |
| --- | --- |
| "Close" | `POPUP_OFF` |
| chapter 3 of the movie (button 8) | `ENABLE_BUTTON 35`; `LINK_MK 2`, where a set-top player stops; `ENABLE_BUTTON 8`; `POPUP_OFF` |
| its relay (button 35) | `ENABLE_BUTTON 8`; `POPUP_OFF` |
| "From the start" | as a chapter, with `LINK_MK 0` |
| another video | `JUMP_TITLE` to it |
| subtitle track 2 | `SET_STREAM 0x0000C002`; `MOVE GPR[100], 2`; `POPUP_OFF` |
| no subtitles | `SET_STREAM 0`; `MOVE GPR[100], 0x1000`; `POPUP_OFF` |
| sound track 2, the movie having subtitles | `GE PSR2, 0x80000000`; `SET_STREAM 0x80024000`; `LT PSR2, 0x80000000`; `SET_STREAM 0x80020000`; `MOVE GPR[102], 2`; `POPUP_OFF` |
| the main menu | `JUMP_TITLE 3` |

The two comparisons ask for the sound track with the subtitles as they are, shown or not, since a
`SET_STREAM` of the sound alone hides them in libbluray (§10.3). `SET_STREAM` names a track by its **place in
the STN table of the PlayList that plays**, the registers keep its number on the disc: a copy of the PlayList
that lists its tracks in another order needs a menu with other commands, hence a clip for each set of
PlayLists whose buttons run the same. A button that starts another title with a sound, and says nothing of the
subtitles, does not run the `MOVE GPR[5], 1` of `bdmvkit` (“the link chose the streams”): that title then sets its
own subtitles, which it would else leave hidden. Since 2.11.0, some of these commands change on a disc with
a button that plays titles in a row or one that resumes: each button that starts another movie also writes
the list it plays, or 0, into `GPR[103]` (`bdmv/title_sequences.py`), and a button that opens a menu suspends
the movie instead of jumping to it, `CALL_TITLE 0` for the main menu (`bdmv/resume.py`).

*What judged it*: the judges of `diagnostics/` (`popup.py`, `semantics.py`), which share no code with the
writer — 481 checks of that disc without a fault on 2026-12-23 —, and VLC 3.0.24 (libbluray 1.4.1): `_preload_m2ts():
loaded 92160 bytes from 00006.m2ts`, the key shows the menu over the movie, and its buttons change the sound,
change and hide the subtitles, reach a chapter, go to the main menu and close the menu. **Then a player**, the
Panasonic DP-UB150, on 2026-12-23: all of this but the chapters, whose buttons ran `POPUP_OFF; LINK_MK 2` on the
disc that it played, and which both judges had let through ([QUALIFICATION.md](QUALIFICATION.md) §5). In VLC, the
button of a chapter now goes there and closes the menu, which opens again whole, the movie being paused or not and
another button being selected meanwhile or not; since libbluray does not leave a button where a set-top player does,
this says nothing of the relays. **The same player, on 2026-12-25**, with the corrected buttons: each goes to its
chapter and the menu closes (which of the two buttons closed it cannot be seen). **Not known**: whether the LG BD350,
which followed no track number before a movie starts (§10.3), follows one during the movie.

## 11. Risks and open points

**Hardware risks, ranked** (none could be cleared without a player; the spike only characterized them):

1. **IG stream PES without DTS** — 🔴 unresolved (§5). Remedy: write the IG PES ourselves (PTS/DTS), then
   validate on a player.
2. **Unusable ATS** — 🟠 fix written and validated (`fix_ats.py`), not proven on a player: a real
   multiplexer schedules the ATS packet by packet according to the buffer model, whereas interpolating
   between two PCRs (~80 ms) assumes a uniform bit rate.
3. **HDMV virtual machine never executed** — 🟠 navigation (jumps, `PLAY_PL_PM`, back to the menu at the end
   of a title, "Menu" button of the remote control, the subtitle choice kept in a register) is only checked
   statically or by BDStyler's own interpreter of the commands.
4. **Audio-only `SET_STREAM` = subtitles turned off** in libbluray (§10.3) — 🟡 to be handled in
   `BdmvWriter`.
5. **x264 profile** — 🟡 the `fast=True` mode of `bdmvkit.encode` produces **Constrained Baseline** (not BD
   compliant; ffprobe shows it on the spike's disc); without `fast`, High@4.1. **Never** to be enabled for a
   real disc: the spike only uses it to go fast.
6. **Format details to qualify** — 🟡 `aspect` at 0 in the MPLS; SDT packets (PID `0x0011`) added by ffmpeg
   and a few null packets (`0x1FFF`) in the clips; `ffprobe` shows a phantom `0x1FFF` stream "outside any
   program" (not declared in the PMT: a demuxing artifact to be explained); `CERTIFICATE/` folder reduced to
   an empty `BACKUP/` (no `id.bdmv`); libbluray's `no timestamp for SPN 0` message with no observed effect.
   To be called defects only after re-reading the standard (level **C**).
7. **PTS/DTS compliance of the video and menus with the decoder model** — 🟡 not demonstrated (menus: 1.001 s
   clip in infinite pause; animated loops not tried).
8. **Pop-up menu shown by one player only** — 🟠 (release 2.4.0) the types of the sub-path and of its clip, the
   absence of an EP map and the times of the segments follow documents and other programs (§10.4); the Panasonic
   DP-UB150 takes them, the buttons of the chapters and their relays included (2026-12-25), no other player was tried.
   A movie copied in another picture size than the one of the menu (1440 × 1080) was not tried
   at all.

**Software and environment risks**

* **Youth of the libraries** (`bdmvkit` 0.8.0, `udfkit` 0.2.1, a single maintainer; `bdmvkit`'s API is
  declared `EXPERIMENTAL`): pin **with hashes**, audit, isolate; plan a way out (option B).
  The spike only installed them in an isolated environment, outside the project.
* **No hardware test**: any compatibility verdict is premature.
* **Windows**: `bdmvkit` is not advertised for Windows (Ubuntu/macOS continuous integration according to its
  roadmap) but works on Windows 11 ARM64 / Python 3.15 (spike); ffmpeg must include `libx264`.
* **Test titles**: libbluray only lists PlayLists of at least 180 s (§3, row 16) — a test bias, not a defect
  of the disc.
* **Environments with application control** (the case of the test machine: compiled `mypy` is blocked
  there): prefer **pure Python** dependencies — which `bdmvkit` and `udfkit` are; no Pillow or pydantic.
* **Licenses**: `bdmvkit` LGPL-3.0-or-later (its README allows use "in programs under any license"; changes
  to the library's code remain LGPL); `udfkit` Apache-2.0; tsMuxeR / ffmpeg called as **subprocesses**
  impose nothing on BDStyler's code (to be checked against the bundled ffmpeg build if it is
  redistributed). BDStyler itself is GPL-3.0-or-later since 2026-12-03 (ARCHITECTURE §8).

## 12. Sources

* cdrkit `udf.c`: <https://sources.debian.org/src/cdrkit/9%3A1.1.11-5/genisoimage/udf.c/> — manual page:
  <https://manpages.debian.org/trixie/genisoimage/mkisofs.1.en.html>
* tsMuxeR: <https://github.com/justdan96/tsMuxer> (`docs/USAGE.md`, `tsMuxer/iso_writer.cpp`,
  `tsMuxer/blurayHelper.cpp`)
* `mkudffs`: <https://man7.org/linux/man-pages/man8/mkudffs.8.html> — `oscdimg`:
  <https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/oscdimg-command-line-options>
  — `pycdlib`: <https://clalancette.github.io/pycdlib/example-creating-udf-iso.html>
* `bdmvkit`: <https://github.com/kajisho5/bdmvkit> · <https://pypi.org/project/bdmvkit/> — files read:
  `bdmvkit/hdmv.py`, `bdmvkit/nav.py`, `bdmvkit/igs.py`
* `udfkit`: <https://github.com/kajisho5/udfkit> · <https://pypi.org/project/udfkit/> — `oncemore`:
  <https://github.com/kajisho5/oncemore>
* Community wiki of the Blu-ray formats (CC BY-SA 3.0): <https://github.com/lw/BluRay/wiki>
* Pop-up menus (§10.4): white paper *2.B Audio Visual Application Format Specifications for BD-ROM* (March
  2005):
  <http://digilabcfu.weebly.com/uploads/1/0/2/3/10237615/2b_bdrom_audiovisualapplication_0305-12955-15269.pdf>
  — *GEM Application Definition* of the Blu-ray Disc Association:
  <https://us.blu-raydisc.com/wp-content/uploads/sites/2/2019/09/bdj_gem_application_definition-15496.pdf> —
  manual of IG Editor: <https://www.dvd-logic.com/downloads/IGEditor.pdf> — patent US 7,978,955 B2:
  <https://patents.google.com/patent/US7978955B2/en> — DiscCraft: <https://github.com/mOqOm/DiscCraft>
  (`crates/bdmv/src/mpls.rs`, `crates/bdmv/src/clpi.rs`, `crates/pgs/src/ig.rs`) — the byte 810:
  <http://forum.doom9.org/archive/index.php/t-181438.html> — a menu and a video of two sizes:
  <https://forum.videohelp.com/threads/376371-MultiAVCHD-pop-up-menu-not-appearing-on-720p-videos> — where
  a player leaves the commands of a button, and the relay: *Scenarist BD User Guide* (Sonic Solutions, May
  2009, part number 800212 rev. N; appendices C and E), read in a copy that is not the publisher's, hence
  without a link; patent application US 2008/0134097 A1 of Sony (figures 28 to 31):
  <https://patents.google.com/patent/US20080134097A1/en>
* UDF: <https://en.wikipedia.org/wiki/Universal_Disk_Format>
* libbluray: <https://code.videolan.org/videolan/libbluray> (Anubis anti-bot challenge: **not bypassed**);
  sources read on the Debian mirror, version 1:1.5.0-3:
  <https://sources.debian.org/src/libbluray/1%3A1.5.0-3/src/libbluray/hdmv/> (`hdmv_insn.h`, `hdmv_vm.c`)
* Spike: [SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md) and the `spikes/bdmvkit/` folder (archived; its judges are
  in `src/bdstyler/diagnostics/`)
